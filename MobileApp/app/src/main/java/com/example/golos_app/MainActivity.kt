package com.example.golos_app

import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.View
import android.view.ViewGroup
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.ImageButton
import android.widget.Spinner
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import com.example.golos_app.com.example.golos_app.SessionManager
import com.example.golos_app.util.TimeUtils
import com.google.android.material.button.MaterialButton
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import retrofit2.Response

class MainActivity : AppCompatActivity() {

    companion object {
        private const val TAG = "MainActivity"
        private const val SHIFT_CHECK_INTERVAL = 30_000L
    }

    private lateinit var btnSettings: ImageButton
    private lateinit var spinnerOperators: Spinner
    private lateinit var spinnerShifts: Spinner
    private lateinit var buttonLogin: MaterialButton

    private lateinit var sharedPreferences: SharedPreferences
    private lateinit var sessionManager: SessionManager
    private val handler = Handler(Looper.getMainLooper())

    private var isSettingsValid = false
    private var isSessionActive = false

    private var selectedUser: User? = null
    private var usersList: List<User> = emptyList()

    private val shiftsList = mutableListOf<Shift>()
    private lateinit var shiftsAdapter: ArrayAdapter<Shift>
    private var selectedShift: Shift? = null

    private var pendingShiftIdFromServer: Int? = null
    private var shiftsLoaded = false
    private var activeSessionFetched = false

    private var sessionPollJob: Job? = null
    @Volatile private var isSessionRequestInFlight = false

    private val shiftCheckRunnable = Runnable { checkShiftTime() }

    private val apiService by lazy { RetrofitClient.createService(ApiService::class.java) }

    // ─────────────────────────────────────────────────────────────
    // LIFECYCLE
    // ─────────────────────────────────────────────────────────────
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        sharedPreferences = getSharedPreferences("UserPrefs", Context.MODE_PRIVATE)
        sessionManager = SessionManager(this)

        spinnerOperators = findViewById(R.id.spinnerOperators)
        spinnerShifts = findViewById(R.id.spinnerShifts)
        buttonLogin = findViewById(R.id.buttonLogin)
        btnSettings = findViewById(R.id.btnSettings)

        setupSettingsButton()
        setupShiftsSpinner()

        resolveAndPersistLineId()
        checkSettings()

        isSessionActive = sharedPreferences.getBoolean("isSessionActive", false)
        buttonLogin.isEnabled = false

        loadOperators()
        loadShifts()

        spinnerOperators.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                selectedUser = usersList.getOrNull(position)
                updateLoginButtonState()
            }
            override fun onNothingSelected(parent: AdapterView<*>?) {
                selectedUser = null
                updateLoginButtonState()
            }
        }

        buttonLogin.setOnClickListener { performLogin() }

        if (isSessionActive) {
            handler.postDelayed(shiftCheckRunnable, SHIFT_CHECK_INTERVAL)
        }
    }

    override fun onStart() {
        super.onStart()
        startSessionPolling()
    }

    override fun onResume() {
        super.onResume()
        resolveAndPersistLineId()
        checkSettings()
        buttonLogin.isEnabled = isSettingsValid && (selectedUser != null) && (selectedShift != null)
    }

    override fun onStop() {
        stopSessionPolling()
        super.onStop()
    }

    override fun onDestroy() {
        handler.removeCallbacks(shiftCheckRunnable)
        super.onDestroy()
    }

    // ─────────────────────────────────────────────────────────────
    // SETTINGS / LINE RESOLUTION
    // ─────────────────────────────────────────────────────────────
    private fun setupSettingsButton() {
        btnSettings.setOnClickListener {
            startActivity(Intent(this, SettingsActivity::class.java))
        }
    }

    /**
     * Берём lineId: AppSettings.selectedLineId → UserPrefs.lineId → SessionManager.getLineId()
     * Синхронизируем UserPrefs с SSOT.
     */
    private fun resolveAndPersistLineId() {
        val app = getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
        val appLine = app.getInt("selectedLineId", -1)
        val userLine = sharedPreferences.getInt("lineId", -1)
        val sessionLine = sessionManager.getLineId()

        val resolved = when {
            appLine != -1 -> appLine
            sessionLine != -1 -> sessionLine
            userLine != -1 -> userLine
            else -> -1
        }

        if (resolved != -1 && userLine != resolved) {
            sharedPreferences.edit().putInt("lineId", resolved).apply()
            val sectionId = app.getInt("selectedSectionId", sessionManager.getSectionId())
            sessionManager.saveSession(
                token = sessionManager.getSessionToken() ?: "",
                userId = sessionManager.getUserId(),
                userName = sharedPreferences.getString("session_user_name", "") ?: "",
                userLogin = sharedPreferences.getString("session_user_login", "") ?: "",
                userRole = sharedPreferences.getString("session_user_role", "") ?: "",
                shiftId = sessionManager.getShiftId(),
                lineId = resolved,
                sectionId = sectionId
            )
            Log.d(TAG, "resolveAndPersistLineId: lineId=$resolved")
        }
    }

    private fun checkSettings() {
        val prefs = getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
        val hasLine = prefs.contains("selectedLineId")
        val hasSection = prefs.contains("selectedSectionId")
        isSettingsValid = hasLine && hasSection
        if (isSettingsValid) {
            val lineId = prefs.getInt("selectedLineId", -1)
            val sectionId = prefs.getInt("selectedSectionId", -1)
            sharedPreferences.edit().putInt("lineId", lineId).putInt("sectionId", sectionId).apply()
            // Синхронизируем с SSOT
            val token = sessionManager.getSessionToken() ?: ""
            if (token.isNotEmpty()) {
                sessionManager.saveSession(
                    token = token,
                    userId = sessionManager.getUserId(),
                    userName = sharedPreferences.getString("session_user_name", "") ?: "",
                    userLogin = sharedPreferences.getString("session_user_login", "") ?: "",
                    userRole = sharedPreferences.getString("session_user_role", "") ?: "",
                    shiftId = sessionManager.getShiftId(),
                    lineId = lineId,
                    sectionId = sectionId
                )
            }
        }
        updateLoginButtonState()
    }

    // ─────────────────────────────────────────────────────────────
    // SHIFTS
    // ─────────────────────────────────────────────────────────────
    private fun setupShiftsSpinner() {
        shiftsAdapter = object : ArrayAdapter<Shift>(this, android.R.layout.simple_spinner_item, shiftsList) {
            override fun getView(position: Int, convertView: View?, parent: ViewGroup): View {
                val v = super.getView(position, convertView, parent) as TextView
                v.text = getItem(position)?.toString() ?: ""
                return v
            }
            override fun getDropDownView(position: Int, convertView: View?, parent: ViewGroup): View {
                val v = super.getDropDownView(position, convertView, parent) as TextView
                v.text = getItem(position)?.toString() ?: ""
                return v
            }
        }
        shiftsAdapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        spinnerShifts.adapter = shiftsAdapter

        spinnerShifts.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(p: AdapterView<*>?, v: View?, position: Int, id: Long) {
                if (position >= 0 && shiftsList.isNotEmpty()) {
                    selectedShift = shiftsList[position]
                    updateLoginButtonState()
                    if (selectedShift != null && !isCurrentTimeInShift(selectedShift!!)) {
                        buttonLogin.isEnabled = false
                    }
                }
            }
            override fun onNothingSelected(p: AdapterView<*>?) {
                selectedShift = null
                updateLoginButtonState()
            }
        }
    }

    private fun loadShifts() {
        shiftsLoaded = false
        lifecycleScope.launch {
            try {
                val response: Response<List<ShiftResponse>> = apiService.getShifts(isActive = true)
                if (response.isSuccessful) {
                    val activeShifts = (response.body() ?: emptyList())
                        .filter { it.isActive }
                        .map { it.toShift() }

                    withContext(Dispatchers.Main) {
                        shiftsList.clear()
                        shiftsList.addAll(activeShifts)
                        shiftsAdapter.notifyDataSetChanged()

                        shiftsLoaded = true
                        applyPendingShiftSelection()

                        if (selectedShift == null && activeShifts.isNotEmpty()) {
                            selectedShift = activeShifts.first()
                        }
                        updateLoginButtonState()
                    }
                } else {
                    showToast("Ошибка загрузки смен: ${response.code()}")
                    showEmptyShiftsState()
                }
            } catch (e: Exception) {
                Log.e(TAG, "Ошибка сети при загрузке смен", e)
                showToast("Ошибка сети: ${e.localizedMessage}")
                showEmptyShiftsState()
            }
        }
    }

    private fun showEmptyShiftsState() {
        val emptyShift = Shift(0, "", "", "", isActive = false)
        shiftsList.clear()
        shiftsList.add(emptyShift)
        shiftsAdapter.notifyDataSetChanged()
        selectedShift = null
        updateLoginButtonState()
    }

    private fun isCurrentTimeInShift(shift: Shift): Boolean {
        val start = TimeUtils.parseFlexible(shift.startsAt)
        val end = TimeUtils.parseFlexible(shift.endsAt)
        val now = java.time.LocalTime.now()
        return if (start.isBefore(end)) {
            now.isAfter(start) && now.isBefore(end)
        } else {
            now.isAfter(start) || now.isBefore(end)
        }
    }

    // ─────────────────────────────────────────────────────────────
    // ACTIVE SESSION POLLING
    // ─────────────────────────────────────────────────────────────
    private fun getSessionCheckIntervalMs(): Long {
        val prefs = getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
        val value = prefs.getLong("session_poll_interval_ms", 60_000L)
        return value.coerceAtLeast(2_000L)
    }

    private fun startSessionPolling() {
        if (sessionPollJob?.isActive == true) return
        sessionPollJob = lifecycleScope.launch {
            while (isActive) {
                fetchActiveSessionForCurrentLine()
                val delayMs = getSessionCheckIntervalMs()
                kotlinx.coroutines.delay(delayMs)
            }
        }
    }

    private fun stopSessionPolling() {
        sessionPollJob?.cancel()
        sessionPollJob = null
    }

    private fun fetchActiveSessionForCurrentLine() {
        val lineId = sharedPreferences.getInt("lineId", -1)
        if (lineId == -1) {
            Log.w(TAG, "fetchActiveSessionForCurrentLine: lineId не задан")
            return
        }
        if (isSessionRequestInFlight) {
            Log.d(TAG, "fetchActiveSessionForCurrentLine: пропущен тик — запрос ещё в полёте")
            return
        }
        isSessionRequestInFlight = true

        lifecycleScope.launch {
            try {
                val respActive = apiService.getSessions(lineId = lineId, isActive = true)
                val sessionsActive = if (respActive.isSuccessful) respActive.body().orEmpty() else emptyList()
                val chosen = sessionsActive.maxByOrNull { it.id }

                if (chosen == null) {
                    withContext(Dispatchers.Main) {
                        Log.d(TAG, "Активная сессия не найдена")
                        activeSessionFetched = true
                        applyPendingShiftSelection()
                    }
                    return@launch
                }

                // Подтягиваем оператора
                var supervisor: User? = chosen.user
                if (supervisor == null) {
                    val usersResp = apiService.getUsers()
                    if (usersResp.isSuccessful) {
                        supervisor = usersResp.body()?.firstOrNull { it.id == chosen.userId }
                    }
                }

                // Подтягиваем смену
                var shift: Shift? = null
                if (shiftsLoaded) {
                    shift = shiftsList.firstOrNull { it.id == chosen.shiftId }
                }
                if (shift == null) {
                    val shiftsResp = apiService.getShifts(isActive = null)
                    if (shiftsResp.isSuccessful) {
                        shift = shiftsResp.body()?.firstOrNull { it.id == chosen.shiftId }?.toShift()
                    }
                }

                withContext(Dispatchers.Main) {
                    // Сохраняем всё в SSOT
                    if (supervisor != null) {
                        sessionManager.saveSession(
                            token = chosen.token,
                            userId = supervisor!!.id,
                            userName = supervisor!!.fullName,
                            userLogin = supervisor!!.login,
                            userRole = supervisor!!.role,
                            shiftId = chosen.shiftId,
                            lineId = chosen.lineId,
                            sectionId = sessionManager.getSectionId()
                        )
                    } else {
                        sessionManager.saveSession(
                            token = chosen.token,
                            userId = chosen.userId,
                            userName = "",
                            userLogin = "",
                            userRole = "",
                            shiftId = chosen.shiftId,
                            lineId = chosen.lineId,
                            sectionId = sessionManager.getSectionId()
                        )
                    }

                    // Окно смены в SSOT
                    shift?.let { s ->
                        sessionManager.setShiftWindow(
                            TimeUtils.normalizeToHHmm(s.startsAt),
                            TimeUtils.normalizeToHHmm(s.endsAt)
                        )
                    }

                    // Если есть и оператор, и смена — сразу заходим
                    if (supervisor != null && shift != null) {
                        startActivity(Intent(this@MainActivity, MainWindowActivity::class.java))
                        finish()
                        return@withContext
                    }

                    pendingShiftIdFromServer = chosen.shiftId
                    activeSessionFetched = true
                    applyPendingShiftSelection()
                }
            } catch (e: Exception) {
                Log.e(TAG, "Ошибка при запросе активной сессии", e)
            } finally {
                isSessionRequestInFlight = false
            }
        }
    }

    private fun applyPendingShiftSelection() {
        val wantedId = pendingShiftIdFromServer ?: return
        if (!shiftsLoaded) return

        val idx = shiftsList.indexOfFirst { it.id == wantedId }
        if (idx >= 0) {
            spinnerShifts.setSelection(idx)
            selectedShift = shiftsList[idx]
            updateLoginButtonState()
            Log.d(TAG, "applyPendingShiftSelection: выставили смену id=$wantedId (pos=$idx)")
        } else {
            Log.d(TAG, "applyPendingShiftSelection: смены с id=$wantedId нет в активных")
        }
    }

    private fun checkShiftTime() {
        val shiftStart = sessionManager.getShiftStart()
        val shiftEnd = sessionManager.getShiftEnd()

        if (shiftStart.isNullOrBlank() || shiftEnd.isNullOrBlank()) {
            Log.d(TAG, "Данные о смене не найдены")
            handler.postDelayed(shiftCheckRunnable, SHIFT_CHECK_INTERVAL)
            return
        }

        val outside = try {
            val start = TimeUtils.parseFlexible(shiftStart)
            val end = TimeUtils.parseFlexible(shiftEnd)
            val now = java.time.LocalTime.now()
            if (start.isBefore(end)) now.isBefore(start) || now.isAfter(end) else now.isBefore(start) && now.isAfter(end)
        } catch (e: Exception) {
            Log.e(TAG, "Ошибка парсинга времени смены", e); false
        }

        if (outside) {
            Log.d(TAG, "Смена закончилась — деактивируем сессию и выходим")
            deactivateCurrentSessionAndExit()
        } else {
            handler.postDelayed(shiftCheckRunnable, SHIFT_CHECK_INTERVAL)
        }
    }

    private fun deactivateCurrentSessionAndExit() {
        sessionManager.closeSessionAndLogout {
            handler.removeCallbacks(shiftCheckRunnable)
            startActivity(Intent(this@MainActivity, MainActivity::class.java))
            finish()
        }
    }

    // ─────────────────────────────────────────────────────────────
    // OPERATORS
    // ─────────────────────────────────────────────────────────────
    private fun setupEmptySpinner() {
        val adapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, listOf("Нет доступных операторов"))
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        spinnerOperators.adapter = adapter
        spinnerOperators.isEnabled = false
        buttonLogin.isEnabled = false
    }

    private fun loadOperators() {
        lifecycleScope.launch {
            try {
                val response: Response<List<User>> = apiService.getUsers()
                if (response.isSuccessful) {
                    val supervisors = (response.body() ?: emptyList())
                        .filter { it.role.equals("supervisor", ignoreCase = true) && it.isActive }

                    if (supervisors.isNotEmpty()) {
                        usersList = supervisors
                        setupSpinner(supervisors)
                        selectedUser = supervisors.first()
                    } else {
                        showToast("Нет активных супервайзеров")
                        setupEmptySpinner()
                    }
                } else {
                    showToast("Ошибка загрузки операторов")
                    setupEmptySpinner()
                }
            } catch (e: Exception) {
                showToast("Ошибка сети: ${e.localizedMessage}")
                setupEmptySpinner()
            }
        }
    }

    private fun setupSpinner(users: List<User>) {
        if (users.isEmpty()) {
            setupEmptySpinner(); return
        }

        val items = users.map { it.fullName } // без «Выберите …»
        val adapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, items)
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        spinnerOperators.adapter = adapter
        spinnerOperators.isEnabled = true

        spinnerOperators.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(p: AdapterView<*>?, v: View?, position: Int, id: Long) {
                if (position >= 0 && position < users.size) {
                    selectedUser = users[position]
                    buttonLogin.isEnabled = isSettingsValid && (selectedUser != null) && (selectedShift != null)
                }
            }
            override fun onNothingSelected(p: AdapterView<*>?) {
                selectedUser = null
                buttonLogin.isEnabled = false
            }
        }
    }

    // ─────────────────────────────────────────────────────────────
    // LOGIN / CREATE SESSION
    // ─────────────────────────────────────────────────────────────
    private fun updateLoginButtonState() {
        val isShiftSelected = selectedShift != null && selectedShift?.isValid() == true
        buttonLogin.isEnabled = isSettingsValid && (selectedUser != null) && isShiftSelected
    }

    private fun performLogin() {
        val shift = selectedShift
        if (shift == null || !shift.isActive) { showToast("Выберите активную смену"); return }
        if (!isCurrentTimeInShift(shift)) { showToast("Текущее время не входит в выбранную смену"); return }

        selectedUser?.let { user ->
            lifecycleScope.launch {
                try {
                    val prefs = getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
                    val selectedLineId = prefs.getInt("selectedLineId", -1)
                    val selectedSectionId = prefs.getInt("selectedSectionId", -1)
                    if (selectedLineId == -1) { showToast("Не выбрана линия производства"); return@launch }

                    val selShiftId = shift.id
                    val request = CreateSessionsRequest(
                        sessions = listOf(CreateSessionItem(userId = user.id, lineId = selectedLineId, shiftId = selShiftId, isActive = true))
                    )

                    val response: Response<List<SessionResponse>> = apiService.createSessions(request)
                    if (response.isSuccessful) {
                        val sessions = response.body().orEmpty()
                        if (sessions.isNotEmpty()) {
                            val s = sessions.first()
                            sessionManager.saveSession(
                                token     = s.token,
                                userId    = user.id,
                                userName  = user.fullName,
                                userLogin = user.login,
                                userRole  = user.role,
                                shiftId   = s.shiftId,
                                lineId    = selectedLineId,
                                sectionId = selectedSectionId
                            )
                            sessionManager.setShiftWindow(
                                TimeUtils.normalizeToHHmm(shift.startsAt),
                                TimeUtils.normalizeToHHmm(shift.endsAt)
                            )
                            startActivity(Intent(this@MainActivity, MainWindowActivity::class.java))
                            finish()
                        } else {
                            showToast("Пустой ответ от сервера")
                        }
                    } else {
                        showToast("Ошибка создания сессии: ${response.code()}")
                    }
                } catch (e: Exception) {
                    showToast("Ошибка сети: ${e.localizedMessage}")
                }
            }
        } ?: showToast("Выберите оператора")
    }

    // ─────────────────────────────────────────────────────────────
    // MISC
    // ─────────────────────────────────────────────────────────────
    private fun showToast(message: String) =
        Toast.makeText(this, message, Toast.LENGTH_SHORT).show()
}
