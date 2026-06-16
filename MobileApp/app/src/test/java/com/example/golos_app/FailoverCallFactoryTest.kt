package com.example.golos_app

import androidx.test.core.app.ApplicationProvider
import okhttp3.Call
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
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
import java.io.IOException
import java.net.ServerSocket
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

@RunWith(RobolectricTestRunner::class)
@Config(application = GolosApp::class, manifest = Config.NONE)
class FailoverCallFactoryTest {

    private lateinit var client: OkHttpClient
    private lateinit var fallbackServer: MockWebServer
    private var primaryPort: Int = -1
    private val noDiscovery: suspend () -> Pair<String, Int>? = { null }

    @Before
    fun setUp() {
        ApplicationProvider.getApplicationContext<GolosApp>()
        client = OkHttpClient.Builder()
            .connectTimeout(1, TimeUnit.SECONDS)
            .readTimeout(1, TimeUnit.SECONDS)
            .writeTimeout(1, TimeUnit.SECONDS)
            .build()
        fallbackServer = MockWebServer().apply {
            enqueue(MockResponse().setResponseCode(200).setBody("OK"))
            enqueue(MockResponse().setResponseCode(200).setBody("OK"))
            start()
        }
        primaryPort = getUnusedLocalPort()
    }

    @After
    fun tearDown() {
        try { fallbackServer.shutdown() } catch (_: Exception) {}
    }

    private fun getUnusedLocalPort(): Int = ServerSocket(0).use { it.localPort }

    @Test
    fun execute_retriesOnFallbackOnIOException() {
        val factory = FailoverCallFactory(client, { "127.0.0.1" to fallbackServer.port }, noDiscovery)

        val request = Request.Builder()
            .url("http://127.0.0.1:${primaryPort}/test")
            .build()

        val call: Call = factory.newCall(request)
        val resp = call.execute()
        assertTrue(resp.isSuccessful)
        assertEquals(fallbackServer.port, resp.request.url.port)
    }

    @Test(expected = IOException::class)
    fun execute_throwsWhenNoFallbackProvided() {
        val client = OkHttpClient.Builder()
            .connectTimeout(1, TimeUnit.SECONDS)
            .readTimeout(1, TimeUnit.SECONDS)
            .writeTimeout(1, TimeUnit.SECONDS)
            .build()
        val factory = FailoverCallFactory(client, { null }, noDiscovery)
        val port = getUnusedLocalPort()
        val request = Request.Builder()
            .url("http://127.0.0.1:${port}/test")
            .build()
        factory.newCall(request).execute()
    }

    @Test
    fun enqueue_retriesOnFallbackOnIOException() {
        val factory = FailoverCallFactory(client, { "127.0.0.1" to fallbackServer.port }, noDiscovery)
        val request = Request.Builder()
            .url("http://127.0.0.1:${primaryPort}/test")
            .build()

        val latch = CountDownLatch(1)
        var ok = false

        factory.newCall(request).enqueue(object : okhttp3.Callback {
            override fun onFailure(call: Call, e: IOException) {
                ok = false
                latch.countDown()
            }
            override fun onResponse(call: Call, response: Response) {
                ok = response.isSuccessful && response.request.url.port == fallbackServer.port
                latch.countDown()
            }
        })

        latch.await(5, TimeUnit.SECONDS)
        assertTrue(ok)
    }
}

