package com.example.golos_app

import android.content.Context
import android.util.Log
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.Response
import java.io.File
import java.io.IOException
import java.util.UUID

data class TaskCreatePayload(
    val taskCreationDatetime: String,
    val supervisorId: Int,
    val lineId: Int,
    val skuId: Int
)

data class QueueMeta(
    val id: String,
    val createdAtMillis: Long,
    var lastAttemptMillis: Long? = null,
    var attempts: Int = 0
)

object TaskUploadQueue {
    private const val TAG = "TaskUploadQueue"
    private const val QUEUE_DIR = "task_queue"
    private const val AUDIO_NAME = "audio.wav"
    private const val PAYLOAD_NAME = "payload.json"
    private const val META_NAME = "meta.json"
    private const val MAX_AGE_MS: Long = 12 * 60 * 60 * 1000 // 12 часов

    fun rootDir(context: Context): File =
        context.getExternalFilesDir(QUEUE_DIR) ?: File(context.filesDir, QUEUE_DIR)

    fun enqueue(context: Context, audioSrc: File, payload: TaskCreatePayload): String {
        val id = System.currentTimeMillis().toString() + "_" + UUID.randomUUID().toString()
        val itemDir = File(rootDir(context), id)
        if (!itemDir.exists()) itemDir.mkdirs()

        val audioDst = File(itemDir, AUDIO_NAME)
        audioSrc.copyTo(audioDst, overwrite = true)

        val payloadJson = """
            {
              "taskCreationDatetime":"${payload.taskCreationDatetime}",
              "supervisorId":${payload.supervisorId},
              "lineId":${payload.lineId},
              "skuId":${payload.skuId}
            }
        """.trimIndent()
        File(itemDir, PAYLOAD_NAME).writeText(payloadJson)

        val metaJson = """
            {
              "id":"$id",
              "createdAtMillis":${System.currentTimeMillis()},
              "attempts":0
            }
        """.trimIndent()
        File(itemDir, META_NAME).writeText(metaJson)

        Log.d(TAG, "Enqueued item $id at ${itemDir.absolutePath}")
        return id
    }

    fun listItems(context: Context): List<File> {
        val dir = rootDir(context)
        if (!dir.exists()) return emptyList()
        return dir.listFiles()?.filter { it.isDirectory }?.sortedBy { it.name } ?: emptyList()
    }

    fun deleteItem(itemDir: File) {
        try {
            itemDir.listFiles()?.forEach { it.delete() }
        } catch (_: Exception) {}
        try { itemDir.delete() } catch (_: Exception) {}
    }

    private fun isExpired(itemDir: File): Boolean {
        val meta = File(itemDir, META_NAME)
        val created = if (meta.exists()) {
            val txt = meta.readText()
            // очень простой разбор, без тяжёлого JSON-парсера
            Regex("\"createdAtMillis\":(\\d+)").find(txt)?.groupValues?.getOrNull(1)?.toLongOrNull()
        } else null
        val createdAt = created ?: itemDir.lastModified()
        return System.currentTimeMillis() - createdAt > MAX_AGE_MS
    }

    suspend fun trySendNow(context: Context, itemDir: File): Pair<Boolean, String?> = withContext(Dispatchers.IO) {
        if (isExpired(itemDir)) {
            deleteItem(itemDir)
            return@withContext false to null
        }

        val audio = File(itemDir, AUDIO_NAME)
        val payloadFile = File(itemDir, PAYLOAD_NAME)
        if (!audio.exists() || !payloadFile.exists()) {
            deleteItem(itemDir)
            return@withContext false to null
        }

        val payloadText = payloadFile.readText()
        fun extractInt(key: String): Int = Regex("\"$key\":(\\d+)").find(payloadText)?.groupValues?.getOrNull(1)?.toInt()
            ?: -1
        fun extractString(key: String): String = Regex("\"$key\":\"([^\"]*)\"").find(payloadText)?.groupValues?.getOrNull(1)
            ?: ""

        val taskCreationDatetime = extractString("taskCreationDatetime")
        val supervisorId = extractInt("supervisorId")
        val lineId = extractInt("lineId")
        val skuId = extractInt("skuId")

        val api = RetrofitClient.createService(ApiService::class.java)

        val requestBody = audio.asRequestBody("audio/wav".toMediaTypeOrNull())
        val audioPart = MultipartBody.Part.createFormData(
            "audio_file",
            "recording_${System.currentTimeMillis()}.wav",
            requestBody
        )

        return@withContext try {
            val resp: Response<TaskResponse> = api.createTask(
                taskCreationDatetime = taskCreationDatetime.toRequestBody("text/plain".toMediaTypeOrNull()),
                supervisorId         = supervisorId.toString().toRequestBody("text/plain".toMediaTypeOrNull()),
                lineId               = lineId.toString().toRequestBody("text/plain".toMediaTypeOrNull()),
                skuId                = skuId.toString().toRequestBody("text/plain".toMediaTypeOrNull()),
                audioFile            = audioPart
            )

            if (resp.isSuccessful && resp.body() != null) {
                val id = resp.body()!!.task_id
                deleteItem(itemDir)
                true to id
            } else {
                val code = resp.code()
                // 4xx считаем неретраибельными (удаляем, чтобы не застревало)
                if (code in 400..499) {
                    Log.w(TAG, "Dropping item ${itemDir.name} due to non-retryable $code")
                    deleteItem(itemDir)
                } else {
                    Log.w(TAG, "Server $code for item ${itemDir.name}, will retry later")
                }
                false to null
            }
        } catch (io: IOException) {
            Log.e(TAG, "IO error sending ${itemDir.name}: ${io.localizedMessage}")
            false to null
        } catch (e: Exception) {
            Log.e(TAG, "Unexpected error for ${itemDir.name}", e)
            false to null
        }
    }
}


