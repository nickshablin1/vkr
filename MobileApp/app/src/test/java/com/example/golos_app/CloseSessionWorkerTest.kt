package com.example.golos_app

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.work.ListenableWorker
import androidx.work.workDataOf
import androidx.work.testing.TestListenableWorkerBuilder
import androidx.work.testing.WorkManagerTestInitHelper
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(application = GolosApp::class)
class CloseSessionWorkerTest {

    private lateinit var context: Context
    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        context = ApplicationProvider.getApplicationContext()
        WorkManagerTestInitHelper.initializeTestWorkManager(context)
        server = MockWebServer()
        server.start()
        // Задаём сохранённый IP для клиента (используется FailoverCallFactory)
        ConnectionManager.saveHostAndPort(context, server.hostName, server.port)
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    private fun buildWorker(token: String = "t", isActive: Boolean = false): CloseSessionWorker {
        val input = workDataOf(
            "KEY_TOKEN" to token,
            "KEY_ACTIVE" to isActive
        )
        return TestListenableWorkerBuilder<CloseSessionWorker>(context)
            .setInputData(input)
            .build()
    }

    @Test
    fun returnsSuccess_on200() {
        server.enqueue(MockResponse().setResponseCode(200).setBody("[]"))

        val worker = buildWorker()
        val result = runBlockingResult(worker)
        assertTrue(result is ListenableWorker.Result.Success)
    }

    @Test
    fun returnsSuccess_on409_or_idempotentDetail() {
        server.enqueue(MockResponse().setResponseCode(409).setBody("{\"detail\":\"уже имеют указанные значения\"}"))

        val worker = buildWorker()
        val result = runBlockingResult(worker)
        assertTrue(result is ListenableWorker.Result.Success)
    }

    @Test
    fun returnsRetry_on429() {
        server.enqueue(MockResponse().setResponseCode(429).setBody("{}"))

        val worker = buildWorker()
        val result = runBlockingResult(worker)
        assertTrue(result is ListenableWorker.Result.Retry)
    }

    private fun runBlockingResult(worker: CloseSessionWorker): ListenableWorker.Result {
        return kotlinx.coroutines.runBlocking { worker.doWork() }
    }
}




