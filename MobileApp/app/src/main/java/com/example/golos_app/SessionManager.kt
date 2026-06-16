package com.example.golos_app.com.example.golos_app

import android.content.Context
import android.os.Handler
import android.os.Looper
import android.util.Log
import com.example.golos_app.ApiService
import com.example.golos_app.SessionUpdateItem
import com.example.golos_app.SessionUpdateRequest
import com.example.golos_app.RetrofitClient
import com.example.golos_app.CloseSessionWorker

/**
 * ЕДИНЫЙ ИСТОЧНИК ПРАВДЫ (SSOT) ДЛЯ СЕССИИ.
 * Храним всё в AppSettings. Для совместимости мигрируем legacy-ключи из UserPrefs.
 *
 * Изменение активности сессии теперь отправляется в ФОНЕ через WorkManager:
 * - SessionManager.closeSessionAndLogout() ставит воркер (is_active=false) и СРАЗУ чистит локальное состояние.
 * - На стороне воркера 409 "уже имеют указанные значения ..." трактуется как успех.
 */
class SessionManager(context: Context) {

    private val appContext = context.applicationContext
    private val mainHandler = Handler(Looper.getMainLooper())

    // Основной storage
    private val prefsApp  = appContext.getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
    // Легаси-ключи проекта — мигрируем, но не считаем их источником правды
    private val prefsUser = appContext.getSharedPreferences("UserPrefs", Context.MODE_PRIVATE)

    @Volatile private var isCloseInFlight = false

    private val SESSION_TIMEOUT = 24 * 60 * 60 * 1000L // 24 часа

    // Единые ключи
    private object K {
        const val SESSION_TOKEN   = "session_token"
        const val USER_ID         = "session_user_id"
        const val USER_NAME       = "session_user_name"
        const val USER_LOGIN      = "session_user_login"
        const val USER_ROLE       = "session_user_role"
        const val SHIFT_ID        = "session_shift_id"
        const val LINE_ID         = "session_line_id"
        const val SECTION_ID      = "session_section_id"
        const val LOGIN_TIME_MS   = "loginTime"
        const val IS_ACTIVE       = "is_session_active"
        const val SHIFT_START     = "shift_start"
        const val SHIFT_END       = "shift_end"
    }

    init {
        migrateFromUserPrefsIfNeeded()
    }

    /** Миграция из UserPrefs в AppSettings один раз при первом запуске менеджера. */
    private fun migrateFromUserPrefsIfNeeded() {
        // если токен уже есть в AppSettings — миграция не нужна
        if (!prefsApp.getString(K.SESSION_TOKEN, null).isNullOrEmpty()) return

        val legacyToken = prefsUser.getString("session_token", null)
            ?: prefsUser.getString("authToken", null)

        val legacyUserId = when {
            prefsUser.contains("session_user_id") -> prefsUser.getInt("session_user_id", -1)
            prefsUser.contains("supervisorId")    -> prefsUser.getInt("supervisorId", -1)
            prefsUser.contains("userId")          -> prefsUser.getInt("userId", -1)
            else -> -1
        }

        val legacyShiftId = when {
            prefsUser.contains("session_shift_id") -> prefsUser.getInt("session_shift_id", -1)
            prefsUser.contains("shiftId")          -> prefsUser.getInt("shiftId", -1)
            prefsUser.contains("shift_id")         -> prefsUser.getInt("shift_id", -1)
            else -> -1
        }

        val legacyLineId = if (prefsUser.contains("lineId")) prefsUser.getInt("lineId", -1) else -1
        val legacySectionId = if (prefsUser.contains("sectionId")) prefsUser.getInt("sectionId", -1) else -1

        if (!legacyToken.isNullOrEmpty() || legacyUserId != -1 || legacyShiftId != -1 || legacyLineId != -1) {
            // читаем текущее значение loginTime ДО edit()
            val existingLoginTime = prefsApp.getLong(K.LOGIN_TIME_MS, 0L)

            prefsApp.edit().apply {
                legacyToken?.let { putString(K.SESSION_TOKEN, it) }
                if (legacyUserId   != -1) putInt(K.USER_ID, legacyUserId)
                if (legacyShiftId  != -1) putInt(K.SHIFT_ID, legacyShiftId)
                if (legacyLineId   != -1) putInt(K.LINE_ID, legacyLineId)
                if (legacySectionId!= -1) putInt(K.SECTION_ID, legacySectionId)
                putBoolean(K.IS_ACTIVE, true)
                if (existingLoginTime == 0L) putLong(K.LOGIN_TIME_MS, System.currentTimeMillis())
            }.apply()
            Log.d("SessionManager", "Migrated legacy session keys from UserPrefs → AppSettings")
        }
    }

    // ===== SAVE / GET =====
    fun saveSession(
        token: String,
        userId: Int,
        userName: String,
        userLogin: String,
        userRole: String,
        shiftId: Int,
        lineId: Int = prefsApp.getInt(K.LINE_ID, -1),
        sectionId: Int = prefsApp.getInt(K.SECTION_ID, -1)
    ) {
        prefsApp.edit()
            .putString(K.SESSION_TOKEN, token)
            .putInt(K.USER_ID, userId)
            .putString(K.USER_NAME, userName)
            .putString(K.USER_LOGIN, userLogin)
            .putString(K.USER_ROLE, userRole)
            .putInt(K.SHIFT_ID, shiftId)
            .putInt(K.LINE_ID, lineId)
            .putInt(K.SECTION_ID, sectionId)
            .putLong(K.LOGIN_TIME_MS, System.currentTimeMillis())
            .putBoolean(K.IS_ACTIVE, true)
            .apply()

        // минимальная синхронизация в UserPrefs для legacy-кода
        prefsUser.edit()
            .putBoolean("isSessionActive", true)
            .putInt("supervisorId", userId)
            .putInt("lineId", lineId)
            .putInt("sectionId", sectionId)
            .putInt("shiftId", shiftId)
            .putString("session_token", token)
            .apply()
    }

    fun setShiftWindow(startHHmm: String?, endHHmm: String?) {
        prefsApp.edit().apply {
            if (startHHmm != null) putString(K.SHIFT_START, startHHmm) else remove(K.SHIFT_START)
            if (endHHmm   != null) putString(K.SHIFT_END,   endHHmm)   else remove(K.SHIFT_END)
        }.apply()
        // дублируем для старых мест
        prefsUser.edit().apply {
            if (startHHmm != null) putString("shift_start", startHHmm) else remove("shift_start")
            if (endHHmm   != null) putString("shift_end",   endHHmm)   else remove("shift_end")
        }.apply()
    }

    fun getSessionToken(): String? = prefsApp.getString(K.SESSION_TOKEN, null)
    fun getUserId(): Int = prefsApp.getInt(K.USER_ID, -1)
    fun getSupervisorId(): Int = getUserId()
    fun getShiftId(): Int = prefsApp.getInt(K.SHIFT_ID, -1)
    fun getLineId(): Int = prefsApp.getInt(K.LINE_ID, -1)
    fun getSectionId(): Int = prefsApp.getInt(K.SECTION_ID, -1)

    fun getShiftStart(): String? = prefsApp.getString(K.SHIFT_START, null)
    fun getShiftEnd(): String? = prefsApp.getString(K.SHIFT_END, null)

    fun isSessionValid(): Boolean {
        val token = getSessionToken()
        val loginTime = prefsApp.getLong(K.LOGIN_TIME_MS, 0L)
        val currentTime = System.currentTimeMillis()
        return !token.isNullOrEmpty() && loginTime > 0 && (currentTime - loginTime) < SESSION_TIMEOUT
    }

    fun isLoggedIn(): Boolean = isSessionValid()

    /**
     * Универсальный способ отправить PATCH на изменение активности сессии в фоне.
     * Сейчас используется для деактивации (isActive=false), но можно и активировать при необходимости.
     */
    fun patchSessionActiveInBackground(isActive: Boolean, onEnqueued: (() -> Unit)? = null) {
        val token = getSessionToken()
        if (!token.isNullOrBlank()) {
            CloseSessionWorker.enqueue(appContext, token, isActive)
        } else {
            Log.w("SessionManager", "patchSessionActiveInBackground: empty token — skip enqueue")
        }
        onEnqueued?.let { mainHandler.post(it) }
    }

    // ===== CLOSE (единая точка закрытия) =====
    /**
     * Закрыть сессию:
     * 1) Поставить фонового воркера (is_active=false),
     * 2) Немедленно локально разлогинить пользователя и очистить SSOT.
     */
    fun closeSessionAndLogout(onFinished: (() -> Unit)? = null) {
        if (isCloseInFlight) {
            onFinished?.let { mainHandler.post(it) }
            return
        }
        isCloseInFlight = true

        // Запомним токен ДО локальной очистки, чтобы воркер знал что патчить
        val token = getSessionToken()
        if (!token.isNullOrBlank()) {
            CloseSessionWorker.enqueue(appContext, token, false)
            Log.d("SessionManager", "closeSession: Work enqueued for token=$token (is_active=false)")
        } else {
            Log.w("SessionManager", "closeSession: empty session token — skip server call")
        }

        // Локальная очистка сразу, чтобы UI моментально «разлогинился»
        logoutInternal()

        isCloseInFlight = false
        onFinished?.let { mainHandler.post(it) }
    }

    // ===== LOGOUT (локальная очистка) =====
    fun logout() = logoutInternal()

    private fun logoutInternal() {
        // Чистим AppSettings
        prefsApp.edit()
            .remove(K.SESSION_TOKEN)
            .remove(K.USER_ID)
            .remove(K.USER_NAME)
            .remove(K.USER_LOGIN)
            .remove(K.USER_ROLE)
            .remove(K.SHIFT_ID)
            .remove(K.LINE_ID)
            .remove(K.SECTION_ID)
            .remove(K.LOGIN_TIME_MS)
            .remove(K.IS_ACTIVE)
            .remove(K.SHIFT_START)
            .remove(K.SHIFT_END)
            .apply()

        // Подчистим UserPrefs (legacy), чтобы не подсасывались старые значения
        prefsUser.edit()
            .remove("isSessionActive")
            .remove("session_token")
            .remove("session_user_id")
            .remove("session_user_name")
            .remove("session_user_login")
            .remove("session_user_role")
            .remove("lineId")
            .remove("shiftId")
            .remove("shift_id")
            .remove("supervisorId")
            .remove("shift_start")
            .remove("shift_end")
            .remove("authToken")
            .apply()
    }
}
