package com.example.golos_app

import android.util.Log
import okhttp3.*
import okio.Timeout
import java.io.IOException
import java.util.concurrent.atomic.AtomicBoolean
import kotlinx.coroutines.runBlocking

/**
 * Call.Factory, делающий повтор запроса на сохранённый IP (fallback)
 * при сетевой ошибке (IOException). Также подставляет сохранённый IP
 * для исходного запроса, если он есть.
 */
class FailoverCallFactory(
    private val client: OkHttpClient,
    private val savedHostPortProvider: () -> Pair<String, Int>?,
    private val discoveryProvider: suspend () -> Pair<String, Int>? = {
        ConnectionManager.discoverAndPersistBlocking(GolosApp.applicationContext())
    }
) : Call.Factory {

    override fun newCall(request: Request): Call {
        return FailoverCall(client, request, savedHostPortProvider, discoveryProvider)
    }

    private class FailoverCall(
        private val client: OkHttpClient,
        private val originalRequest: Request,
        private val savedHostPortProvider: () -> Pair<String, Int>?,
        private val discoveryProvider: suspend () -> Pair<String, Int>?
    ) : Call {

        private val executed = AtomicBoolean(false)
        @Volatile private var canceled = false
        @Volatile private var currentCall: Call? = null

        private fun rewriteTo(host: String, port: Int, req: Request): Request {
            val url = req.url
            val newUrl = url.newBuilder().host(host).port(port).build()
            return req.newBuilder().url(newUrl).build()
        }

        private fun applySavedHostIfAny(req: Request): Request {
            val saved = savedHostPortProvider()
            return if (saved != null) {
                val (h, p) = saved
                val url = req.url
                if (url.host != h || url.port != p) rewriteTo(h, p, req) else req
            } else req
        }

        override fun execute(): Response {
            if (!executed.compareAndSet(false, true)) throw IllegalStateException("Already Executed")
            var firstRequest = applySavedHostIfAny(originalRequest)
            val url = firstRequest.url
            try {
                val call1 = client.newCall(firstRequest)
                currentCall = call1
                return call1.execute()
            } catch (e: IOException) {
                if (canceled) throw e
                // Попытка найти новый IP через mDNS и сохранить
                val discovered: Pair<String, Int>? = runBlocking { discoveryProvider() }
                val saved = savedHostPortProvider()
                if (discovered != null || saved != null) {
                    val (h, p) = (discovered ?: saved!!)
                    if (url.host != h || url.port != p) {
                        val newReq = rewriteTo(h, p, originalRequest)
                        Log.w("Failover", "Connection failed (${url.host}:${url.port}), retry on $h:$p")
                        val call2 = client.newCall(newReq)
                        currentCall = call2
                        return call2.execute()
                    }
                }
                throw e
            }
        }

        override fun enqueue(responseCallback: Callback) {
            if (!executed.compareAndSet(false, true)) throw IllegalStateException("Already Executed")
            var firstRequest = applySavedHostIfAny(originalRequest)
            val url = firstRequest.url
            val call1 = client.newCall(firstRequest)
            currentCall = call1
            call1.enqueue(object : Callback {
                override fun onFailure(call: Call, e: IOException) {
                    if (canceled) { responseCallback.onFailure(this@FailoverCall, e); return }
                    // Попытка найти новый IP через mDNS и сохранить
                    val discovered: Pair<String, Int>? = runBlocking { discoveryProvider() }
                    val saved = savedHostPortProvider()
                    if (discovered != null || saved != null) {
                        val (h, p) = (discovered ?: saved!!)
                        if (url.host != h || url.port != p) {
                            val newReq = rewriteTo(h, p, originalRequest)
                            Log.w("Failover", "Connection failed (${url.host}:${url.port}), retry on $h:$p")
                            val call2 = client.newCall(newReq)
                            currentCall = call2
                            call2.enqueue(responseCallback)
                            return
                        }
                    }
                    responseCallback.onFailure(this@FailoverCall, e)
                }
                override fun onResponse(call: Call, response: Response) {
                    responseCallback.onResponse(this@FailoverCall, response)
                }
            })
        }

        override fun cancel() { canceled = true; currentCall?.cancel() }
        override fun isExecuted(): Boolean = executed.get()
        override fun isCanceled(): Boolean = canceled
        override fun clone(): Call = FailoverCall(client, originalRequest, savedHostPortProvider, discoveryProvider)
        override fun request(): Request = originalRequest
        override fun timeout(): Timeout = currentCall?.timeout() ?: Timeout.NONE
    }
}

// Интерцептор сохранения больше не требуется — IP сохраняется при mDNS-обнаружении
