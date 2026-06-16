package com.example.golos_app

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File

@RunWith(RobolectricTestRunner::class)
class TaskUploadQueueTest {

    private lateinit var context: Context
    private lateinit var queueRoot: File
    private lateinit var audioSample: File
    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        context = ApplicationProvider.getApplicationContext()
        queueRoot = TaskUploadQueue.rootDir(context)
        queueRoot.deleteRecursively()
        queueRoot.mkdirs()
        audioSample = File.createTempFile("sample_audio", ".wav").apply {
            writeBytes(ByteArray(16) { it.toByte() })
        }
        // Убедимся, что синглтон Application инициализирован
        ApplicationProvider.getApplicationContext<GolosApp>()
    }

    @After
    fun tearDown() {
        queueRoot.deleteRecursively()
        if (this::server.isInitialized) {
            server.shutdown()
        }
    }

    @Test
    fun enqueue_createsAudioPayloadAndMeta() {
        val payload = TaskCreatePayload(
            taskCreationDatetime = "2025-02-01T10:00:00Z",
            supervisorId = 42,
            lineId = 7,
            skuId = 11
        )
        val id = TaskUploadQueue.enqueue(context, audioSample, payload)

        val items = TaskUploadQueue.listItems(context)
        assertEquals(1, items.size)
        val itemDir = items.first()
        assertTrue(itemDir.name.contains(id))

        val audioFile = File(itemDir, "audio.wav")
        val payloadFile = File(itemDir, "payload.json")
        val metaFile = File(itemDir, "meta.json")

        assertTrue(audioFile.exists())
        assertTrue(payloadFile.exists())
        assertTrue(metaFile.exists())

        val payloadJson = payloadFile.readText()
        assertTrue(payloadJson.contains("\"supervisorId\":42"))
        assertTrue(payloadJson.contains("\"lineId\":7"))
        assertTrue(payloadJson.contains("\"skuId\":11"))

        val metaJson = metaFile.readText()
        assertTrue(metaJson.contains("\"id\":\"$id\""))
        assertTrue(metaJson.contains("\"attempts\":0"))
    }

    @Test
    fun trySendNow_successResponseDeletesFolder() = runBlocking {
        prepareServerWithSuccessfulResponse()
        val payload = TaskCreatePayload(
            taskCreationDatetime = "2025-02-01T10:00:00Z",
            supervisorId = 1,
            lineId = 2,
            skuId = 3
        )
        TaskUploadQueue.enqueue(context, audioSample, payload)
        val itemDir = TaskUploadQueue.listItems(context).first()

        val (ok, taskId) = TaskUploadQueue.trySendNow(context, itemDir)

        assertTrue(ok)
        assertEquals("task-123", taskId)
        assertFalse(itemDir.exists())
    }

    @Test
    fun trySendNow_serverErrorKeepsItemAndReturnsFalse() = runBlocking {
        prepareServerWithError()
        val payload = TaskCreatePayload(
            taskCreationDatetime = "2025-03-01T11:00:00Z",
            supervisorId = 9,
            lineId = 8,
            skuId = 7
        )
        TaskUploadQueue.enqueue(context, audioSample, payload)
        val itemDir = TaskUploadQueue.listItems(context).first()

        val (ok, taskId) = TaskUploadQueue.trySendNow(context, itemDir)

        assertFalse(ok)
        assertEquals(null, taskId)
        assertTrue(itemDir.exists())
    }

    private fun prepareServerWithSuccessfulResponse() {
        server = MockWebServer().apply {
            enqueue(
                MockResponse()
                    .setResponseCode(200)
                    .setBody("""{"task_id":"task-123","status":"CREATED"}""")
            )
            start()
        }
        ConnectionManager.saveHostAndPort(context, server.hostName, server.port)
        assertNotNull(ConnectionManager.getSavedHostAndPort(context).first)
    }

    private fun prepareServerWithError() {
        server = MockWebServer().apply {
            enqueue(MockResponse().setResponseCode(500))
            start()
        }
        ConnectionManager.saveHostAndPort(context, server.hostName, server.port)
    }
}

