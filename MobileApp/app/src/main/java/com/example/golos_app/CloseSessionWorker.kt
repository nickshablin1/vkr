package com.example.golos_app

import android.content.Context
import android.util.Log
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.Data
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import kotlinx.coroutines.coroutineScope
import org.json.JSONObject
import retrofit2.Response
import java.io.IOException
import java.util.concurrent.TimeUnit

/**
 * Фоновый воркер, который отправляет PATCH /v1/users/sessions
 * для изменения активности сессии (is_active = true/false).
 *
 * Особенности:
 * - 409 "уже имеют указанные значения" → считаем УСПЕХОМ (идемпотентность).
 * - 5xx/429/IOException → RETRY с экспоненциальной задержкой.
 * - Остальные 4xx → УСПЕХ (чтобы не зациклиться).
 */
class CloseSessionWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result = coroutineScope {
        val token = inputData.getString(KEY_TOKEN)?.trim().orEmpty()
        val targetActive = inputData.getBoolean(KEY_ACTIVE, false)

        if (token.isEmpty()) {
            Log.w(TAG, "Empty token in inputData — finishing as success")
            return@coroutineScope Result.success()
        }

        val api = RetrofitClient.createService(ApiService::class.java)
        try {
            val resp: Response<List<SessionResponse>> = api.updateSessions(
                SessionUpdateRequest(
                    sessions = listOf(
                        SessionUpdateItem(
                            token = token,
                            isActive = targetActive
                        )
                    )
                )
            )

            if (resp.isSuccessful) {
                Log.d(TAG, "PATCH OK (${resp.code()}) for token=$token → is_active=$targetActive")
                Result.success()
            } else {
                val code = resp.code()
                val errorRaw = resp.errorBody()?.string().orEmpty()
                val detail = try { JSONObject(errorRaw).optString("detail", "") } catch (_: Exception) { "" }

                when {
                    // Идемпотентный конфликт — уже в нужном состоянии
                    code == 409 || detail.contains("уже имеют указанные значения", ignoreCase = true) -> {
                        Log.i(TAG, "409 idempotent — treating as success for token=$token")
                        Result.success()
                    }
                    // Транзиентные: дадим RETRY
                    code == 429 || code in 500..599 -> {
                        Log.w(TAG, "Server $code — will retry later")
                        Result.retry()
                    }
                    // Остальные 4xx (например 401/404) — завершаем без ретраев
                    else -> {
                        Log.w(TAG, "Non-retryable $code — finishing as success")
                        Result.success()
                    }
                }
            }
        } catch (io: IOException) {
            Log.e(TAG, "Network IO error: ${io.localizedMessage}")
            Result.retry()
        } catch (e: Exception) {
            Log.e(TAG, "Unexpected error", e)
            Result.retry()
        }
    }

    companion object {
        private const val TAG = "CloseSessionWorker"
        private const val UNIQUE_PREFIX = "close_session_"

        // input keys
        private const val KEY_TOKEN = "KEY_TOKEN"
        private const val KEY_ACTIVE = "KEY_ACTIVE"

        /**
         * Поставить воркер в очередь (unique work) для конкретного токена сессии.
         */
        fun enqueue(context: Context, token: String, isActive: Boolean) {
            val data: Data = workDataOf(
                KEY_TOKEN to token,
                KEY_ACTIVE to isActive
            )

            val constraints = Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()

            val request = OneTimeWorkRequestBuilder<CloseSessionWorker>()
                .setInputData(data)
                .setConstraints(constraints)
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 15, TimeUnit.SECONDS)
                .addTag(TAG)
                .build()

            WorkManager.getInstance(context).enqueueUniqueWork(
                UNIQUE_PREFIX + token,
                ExistingWorkPolicy.REPLACE,
                request
            )
        }
    }
}
