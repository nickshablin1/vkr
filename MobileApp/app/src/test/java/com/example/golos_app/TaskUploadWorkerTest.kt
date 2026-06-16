package com.example.golos_app

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.work.ListenableWorker
import androidx.work.testing.TestListenableWorkerBuilder
import androidx.work.testing.WorkManagerTestInitHelper
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File

@RunWith(RobolectricTestRunner::class)
class TaskUploadWorkerTest {

    private lateinit var context: Context
    private lateinit var queueRoot: File
    private lateinit var audioSample: File
    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        context = ApplicationProvider.getApplicationContext()
        WorkManagerTestInitHelper.initializeTestWorkManager(context)
        queueRoot = TaskUploadQueue.rootDir(context)
        queueRoot.deleteRecursively()
        queueRoot.mkdirs()
        audioSample = File.createTempFile("sample_audio_worker", ".wav").apply {
            writeBytes(ByteArray(32) { it.toByte() })
        }
        // Убедимся, что Application инициализирован (RetrofitClient использует GolosApp)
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
    fun worker_sendsQueuedItemsAndClearsDirectory() = runBlocking {
        server = MockWebServer().apply {
            enqueue(MockResponse().setResponseCode(200).setBody("""{"task_id":"task-1","status":"CREATED"}"""))
            enqueue(MockResponse().setResponseCode(200).setBody("""{"task_id":"task-2","status":"CREATED"}"""))
            start()
        }
        ConnectionManager.saveHostAndPort(context, server.hostName, server.port)

        TaskUploadQueue.enqueue(
            context,
            audioSample,
            TaskCreatePayload("2025-02-01T10:00:00Z", supervisorId = 1, lineId = 1, skuId = 1)
        )
        TaskUploadQueue.enqueue(
            context,
            audioSample,
            TaskCreatePayload("2025-02-01T10:05:00Z", supervisorId = 2, lineId = 2, skuId = 2)
        )

        val worker = TestListenableWorkerBuilder<TaskUploadWorker>(context).build()
        val result = worker.doWork()

        assertTrue(result is ListenableWorker.Result.Success)
        assertTrue(TaskUploadQueue.listItems(context).isEmpty())
    }

    @Test
    fun worker_retriesWhenServerKeepsItems() = runBlocking {
        server = MockWebServer().apply {
            enqueue(MockResponse().setResponseCode(500))
            start()
        }
        ConnectionManager.saveHostAndPort(context, server.hostName, server.port)

        TaskUploadQueue.enqueue(
            context,
            audioSample,
            TaskCreatePayload("2025-02-01T11:00:00Z", supervisorId = 3, lineId = 3, skuId = 3)
        )

        val worker = TestListenableWorkerBuilder<TaskUploadWorker>(context).build()
        val result = worker.doWork()

        assertTrue(result is ListenableWorker.Result.Retry)
        assertTrue(TaskUploadQueue.listItems(context).isNotEmpty())
    }
}

