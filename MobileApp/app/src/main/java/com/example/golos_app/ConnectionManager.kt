package com.example.golos_app

import android.content.Context
import android.net.nsd.NsdManager
import android.net.wifi.WifiManager
import android.os.Handler
import android.os.Looper
import android.util.Log
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.coroutines.runBlocking
import java.io.IOException
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.Socket
import kotlin.coroutines.resume

/**
 * Алгоритм инициализации:
 * 1) Регистрируем сохранённый fallback (если есть) — он переживает перезапуск.
 * 2) Пытаемся быстро найти primary-кандидата:
 *    - прямой resolve voiceapi.local
 *    - строгий NSD (_http._tcp.), host=voiceapi.local, port=8000
 *    и проверяем TCP-доступ.
 * 3) Если нашли — ставим primary-кандидата в RetrofitClient (НЕ сохраняем в prefs сразу).
 *    Сохранение произойдёт после ЛЮБОГО успешного ответа (PersistOnSuccessInterceptor).
 * 4) Если не нашли — остаёмся на сохранённом fallback (если был) или на дефолтном baseUrl.
 */
object ConnectionManager {

    private const val TAG = "ConnectionManager"

    // Жёсткая цель
    const val TARGET_HOSTNAME = "voiceapi.local"
    const val TARGET_PORT = 8000

    // Prefs для "липкого" IP
    private const val PREFS = "server_prefs"
    private const val KEY_HOST = "last_host"
    private const val KEY_PORT = "last_port"

    suspend fun initBaseUrl(context: Context, nsdTimeoutMs: Long = 2500L): String {
        val (savedHost, savedPort) = getSavedHostAndPort(context)
        // Шаг 1: если нет сохранённого IP — пытаемся найти через mDNS/DNS и сохраняем
        if (savedHost.isNullOrBlank() || savedPort == null) {
            val found = discoverAndPersistBlocking(context, nsdTimeoutMs)
            return if (found != null) {
                Log.i(TAG, "Discovered and saved: ${found.first}:${found.second}")
                "http://${found.first}:${found.second}/"
            } else {
                Log.e(TAG, "No saved IP and discovery failed")
                "http://0.0.0.0/"
            }
        }
        // Шаг 2: если сохранённый IP недоступен — возвращаемся к шагу 1 (повторное обнаружение)
        return if (isTcpReachable(savedHost, savedPort, 1500)) {
            "http://$savedHost:$savedPort/"
        } else {
            val found = discoverAndPersistBlocking(context, nsdTimeoutMs)
            if (found != null) {
                Log.w(TAG, "Saved not reachable, discovered new: ${found.first}:${found.second}")
                "http://${found.first}:${found.second}/"
            } else {
                Log.e(TAG, "Saved not reachable and discovery failed")
                "http://0.0.0.0/"
            }
        }
    }

    fun getSavedHostAndPort(context: Context): Pair<String?, Int?> {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val host = prefs.getString(KEY_HOST, null)
        val port = prefs.getInt(KEY_PORT, -1).let { if (it <= 0) null else it }
        return host to port
    }

    fun saveHostAndPort(context: Context, host: String, port: Int) {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        prefs.edit().putString(KEY_HOST, host).putInt(KEY_PORT, port).apply()
        Log.d(TAG, "Saved server $host:$port")
    }

    /**
     * Блокирующее mDNS/DNS-обнаружение и немедленное сохранение IP.
     * Возвращает найденную пару (host, port) либо null.
     */
    fun discoverAndPersistBlocking(context: Context, nsdTimeoutMs: Long = 2500L): Pair<String, Int>? = runBlocking {
        // 1) Прямой DNS/mDNS resolve
        val resolved = resolveOnce(TARGET_HOSTNAME)
        if (!resolved.isNullOrBlank()) {
            if (isTcpReachable(resolved, TARGET_PORT, 1500)) {
                saveHostAndPort(context, resolved, TARGET_PORT)
                return@runBlocking resolved to TARGET_PORT
            }
        }
        // 2) Строгий NSD
        val nsdFound = try { discoverStrictWithNsd(context, TARGET_HOSTNAME, TARGET_PORT, nsdTimeoutMs) } catch (_: Exception) { null }
        if (nsdFound != null) {
            val (host, port) = nsdFound
            if (isTcpReachable(host, port, 1500)) {
                saveHostAndPort(context, host, port)
                return@runBlocking host to port
            }
        }
        null
    }

    private suspend fun resolveOnce(hostname: String): String? = withContext(Dispatchers.IO) {
        try { InetAddress.getByName(hostname).hostAddress } catch (_: Exception) { null }
    }

    /**
     * Тихая проверка доступности: TCP connect без HTTP (избавляемся от "GET /" -> 404).
     */
    suspend fun isTcpReachable(host: String, port: Int, timeoutMs: Int = 2000): Boolean =
        withContext(Dispatchers.IO) {
            try {
                Socket().use { it.connect(InetSocketAddress(host, port), timeoutMs) }
                true
            } catch (_: IOException) {
                false
            }
        }

    /**
     * Строгий NSD: ищем только _http._tcp., резолвим, берём совпадение host=voiceapi.local, port=8000.
     * Возвращаем IP (hostAddress) и порт. Таймаут без корутинных таймеров, через Handler.
     * Важно: NSD-API дергаем с main looper.
     */
    private suspend fun discoverStrictWithNsd(
        context: Context,
        expectedHostname: String,
        expectedPort: Int,
        timeoutMs: Long
    ): Pair<String, Int>? = withContext(Dispatchers.Main) {
        suspendCancellableCoroutine { cont ->
            val nsd = context.getSystemService(Context.NSD_SERVICE) as NsdManager
            val wifi = context.applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
            val lock = wifi.createMulticastLock("mdns-lock").apply { setReferenceCounted(false); acquire() }

            val serviceType = "_http._tcp."
            var resolved = false
            var discoveryListener: NsdManager.DiscoveryListener? = null

            val resolveListener = object : NsdManager.ResolveListener {
                override fun onResolveFailed(serviceInfo: android.net.nsd.NsdServiceInfo?, errorCode: Int) {}
                override fun onServiceResolved(info: android.net.nsd.NsdServiceInfo) {
                    val hostName = info.host.hostName ?: ""
                    val hostAddr = info.host.hostAddress ?: ""
                    val port = info.port
                    val hostnameOk = hostName.equals(expectedHostname, true)
                    val portOk = (port == expectedPort)
                    if (hostnameOk && portOk && hostAddr.isNotBlank() && !resolved) {
                        resolved = true
                        stopDiscoverySafe(nsd, discoveryListener)
                        try { if (lock.isHeld) lock.release() } catch (_: Throwable) {}
                        cont.resume(hostAddr to port)
                    }
                }
            }

            discoveryListener = object : NsdManager.DiscoveryListener {
                override fun onDiscoveryStarted(regType: String) {}
                override fun onServiceFound(serviceInfo: android.net.nsd.NsdServiceInfo) {
                    if (serviceInfo.serviceType == serviceType) {
                        try { nsd.resolveService(serviceInfo, resolveListener) } catch (_: Exception) {}
                    }
                }
                override fun onServiceLost(serviceInfo: android.net.nsd.NsdServiceInfo) {}
                override fun onDiscoveryStopped(serviceType: String) {}
                override fun onStartDiscoveryFailed(serviceType: String, errorCode: Int) { stopDiscoverySafe(nsd, this) }
                override fun onStopDiscoveryFailed(serviceType: String, errorCode: Int) { stopDiscoverySafe(nsd, this) }
            }

            try { nsd.discoverServices(serviceType, NsdManager.PROTOCOL_DNS_SD, discoveryListener!!) } catch (_: Exception) {}

            // Таймаут via Handler, без GlobalScope
            val handler = Handler(Looper.getMainLooper())
            val startedAt = System.currentTimeMillis()
            fun tick() {
                if (resolved || cont.isCompleted) return
                val elapsed = System.currentTimeMillis() - startedAt
                if (elapsed >= timeoutMs) {
                    stopDiscoverySafe(nsd, discoveryListener)
                    try { if (lock.isHeld) lock.release() } catch (_: Throwable) {}
                    cont.resume(null)
                } else {
                    handler.postDelayed({ tick() }, 200)
                }
            }
            tick()

            cont.invokeOnCancellation {
                stopDiscoverySafe(nsd, discoveryListener)
                try { if (lock.isHeld) lock.release() } catch (_: Throwable) {}
            }
        }
    }

    private fun stopDiscoverySafe(nsd: NsdManager, listener: NsdManager.DiscoveryListener?) {
        try { if (listener != null) nsd.stopServiceDiscovery(listener) } catch (_: Throwable) {}
    }
}
