package com.example.golos_app

import android.content.Context
import android.content.DialogInterface
import android.content.Intent
import android.os.Bundle
import android.util.Log
import android.view.LayoutInflater
import android.widget.*
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import com.example.golos_app.com.example.golos_app.SessionManager
import com.example.golos_app.util.TimeUtils
import com.google.android.material.floatingactionbutton.FloatingActionButton
import com.google.android.material.textfield.TextInputEditText
import com.google.android.material.textfield.TextInputLayout
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.POST
import java.util.UUID

class SettingsActivity : AppCompatActivity() {

    // ── Пользовательская секция (линии/участки)
    private lateinit var spinnerLines: Spinner
    private lateinit var spinnerSections: Spinner

    private lateinit var btnBack: ImageButton
    private lateinit var btnSave: Button
    private lateinit var btnAdminSettingsFab: FloatingActionButton

    // Текущие значения (информационные подписи)
    private lateinit var tvCurrentLine: TextView
    private lateinit var tvCurrentSection: TextView
    private lateinit var tvCurrentUser: TextView
    private lateinit var tvCurrentShift: TextView

    private var linesList: List<LineResponse> = emptyList()
    private var sectionsList: List<SectionResponse> = emptyList()

    private val linesAdapter by lazy { ArrayAdapter<String>(this, android.R.layout.simple_spinner_item) }
    private val sectionsAdapter by lazy { ArrayAdapter<String>(this, android.R.layout.simple_spinner_item) }

    private val apiService by lazy { RetrofitClient.createService(ApiService::class.java) }
    private val sessionManager by lazy { SessionManager(this) }

    // Pending значения (то, что выбрано сейчас в UI)
    private var pendingLineId: Int? = null
    private var pendingLineName: String? = null
    private var pendingSectionId: Int? = null
    private var pendingSectionName: String? = null

    // Базовые сохранённые значения (для сравнения "изменилось ли")
    private var baselineLineId: Int? = null
    private var baselineSectionId: Int? = null

    private var isInitializing = false

    // ── Мини-интерфейс для /v1/users/login ───────────────────────────────────
    private interface AuthApi {
        @POST("/v1/users/login")
        suspend fun login(@Body body: okhttp3.RequestBody): Response<okhttp3.ResponseBody>
    }
    private val authApi by lazy { RetrofitClient.createService(AuthApi::class.java) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_settings)

        setupViews()

        // Восстанавливаем исходные сохранённые (baseline) и текущие pending значения
        restoreBaselineFromPrefs()
        restorePendingFromSavedOrFallbacks()

        isInitializing = true
        loadLines()

        updateCurrentSelectionLabels()
        updateCurrentSessionLabels()
        updateSaveButtonState()
    }

    private fun setupViews() {
        spinnerLines = findViewById(R.id.spinnerLines)
        spinnerSections = findViewById(R.id.spinnerSections)

        btnBack = findViewById(R.id.btnBack)
        btnSave = findViewById(R.id.SaveChangesbutton)
        btnAdminSettingsFab = findViewById(R.id.btnAdminSettingsFab)

        tvCurrentLine = findViewById(R.id.tvCurrentLineValue)
        tvCurrentSection = findViewById(R.id.tvCurrentSectionValue)
        tvCurrentUser = findViewById(R.id.tvCurrentUserValue)
        tvCurrentShift = findViewById(R.id.tvCurrentShiftValue)

        linesAdapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        sectionsAdapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)

        spinnerLines.adapter = linesAdapter
        spinnerSections.adapter = sectionsAdapter
        spinnerSections.isEnabled = false

        btnBack.setOnClickListener { finish() }

        btnAdminSettingsFab.setOnClickListener {
            promptAdminLoginThenOpen()
        }

        btnSave.setOnClickListener { onSaveClicked() }
        btnSave.isEnabled = false

        spinnerLines.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(p0: AdapterView<*>?, v: android.view.View?, position: Int, id: Long) {
                if (isInitializing) return
                if (position >= 0 && linesList.isNotEmpty()) {
                    val line = linesList[position]
                    pendingLineId = line.id
                    pendingLineName = line.lineName
                    // Смена линии сбрасывает участок
                    pendingSectionId = null
                    pendingSectionName = null
                    resetSectionsUi()
                    loadSections(line.id)
                }
                updateSaveButtonState()
            }
            override fun onNothingSelected(p0: AdapterView<*>?) {}
        }

        spinnerSections.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(p0: AdapterView<*>?, v: android.view.View?, position: Int, id: Long) {
                if (isInitializing) return
                if (position >= 0 && sectionsList.isNotEmpty()) {
                    val section = sectionsList[position]
                    pendingSectionId = section.id
                    pendingSectionName = section.sectionName
                }
                updateSaveButtonState()
            }
            override fun onNothingSelected(p0: AdapterView<*>?) {}
        }
    }

    // ── Диалог логина администратора перед входом в админ-экран ───────────────
    private fun promptAdminLoginThenOpen() {
        val dialogView = LayoutInflater.from(this).inflate(R.layout.dialog_admin_login, null, false)
        val tilLogin = dialogView.findViewById<TextInputLayout>(R.id.tilLogin)
        val etLogin = dialogView.findViewById<TextInputEditText>(R.id.etLogin)
        val tilPassword = dialogView.findViewById<TextInputLayout>(R.id.tilPassword)
        val etPassword = dialogView.findViewById<TextInputEditText>(R.id.etPassword)
        val progress = dialogView.findViewById<ProgressBar>(R.id.pbLoading)

        val dlg = AlertDialog.Builder(this)
            .setTitle("Вход администратора")
            .setView(dialogView)
            .setPositiveButton("Войти", null)
            .setNegativeButton("Отмена") { dialog: DialogInterface, _ -> dialog.dismiss() }
            .create()
        dlg.setCancelable(true)

        dlg.setOnShowListener {
            val btn = dlg.getButton(DialogInterface.BUTTON_POSITIVE)
            btn.setOnClickListener {
                tilLogin.error = null; tilPassword.error = null
                val login = etLogin.text?.toString()?.trim().orEmpty()
                val pass = etPassword.text?.toString()?.trim().orEmpty()

                var hasError = false
                if (login.isEmpty()) { tilLogin.error = "Введите логин"; hasError = true }
                if (pass.isEmpty()) { tilPassword.error = "Введите пароль"; hasError = true }
                if (hasError) return@setOnClickListener

                progress.visibility = android.view.View.VISIBLE
                btn.isEnabled = false

                lifecycleScope.launch {
                    val result = withContext(Dispatchers.IO) {
                        try {
                            val json = JSONObject()
                                .put("login", login)
                                .put("password", pass)
                                .toString()
                            val body = json.toRequestBody("application/json; charset=utf-8".toMediaType())
                            val resp = authApi.login(body)

                            val text = resp.body()?.string()
                                ?: resp.errorBody()?.string()
                                ?: ""

                            Pair(resp.isSuccessful, text)
                        } catch (e: Exception) {
                            Log.e("SettingsActivity", "login error", e)
                            Pair(false, "{\"detail\":\"Ошибка сети\"}")
                        }
                    }

                    progress.visibility = android.view.View.GONE
                    btn.isEnabled = true

                    val (ok, text) = result
                    try {
                        val j = JSONObject(text)

                        // Если сервер вернул detail — показать как есть
                        if (j.has("detail")) {
                            Toast.makeText(this@SettingsActivity, j.getString("detail"), Toast.LENGTH_LONG).show()
                            return@launch
                        }

                        val success = j.optBoolean("success", false)
                        val role = j.optString("role", "")

                        if (ok && success && role.equals("admin", true)) {
                            // Одноразовый пропуск (2 минуты)
                            val token = UUID.randomUUID().toString()
                            getSharedPreferences("AdminGate", Context.MODE_PRIVATE)
                                .edit()
                                .putString("token", token)
                                .putLong("ts", System.currentTimeMillis())
                                .apply()

                            dlg.dismiss()
                            val intent = Intent(this@SettingsActivity, AdminSettingsActivity::class.java)
                            intent.putExtra(AdminSettingsActivity.EXTRA_ADMIN_TOKEN, token)
                            startActivity(intent)
                        } else {
                            if (role.isNotEmpty() && !role.equals("admin", true)) {
                                Toast.makeText(this@SettingsActivity, "Пользователь не администратор", Toast.LENGTH_LONG).show()
                            } else {
                                Toast.makeText(this@SettingsActivity, "Не удалось выполнить вход", Toast.LENGTH_LONG).show()
                            }
                        }
                    } catch (_: Exception) {
                        Toast.makeText(this@SettingsActivity, text.ifBlank { "Ошибка входа" }, Toast.LENGTH_LONG).show()
                    }
                }
            }
        }

        dlg.show()
    }

    // ── Лоадеры данных ────────────────────────────────────────────────────────
    private fun resetSectionsUi() {
        sectionsList = emptyList()
        sectionsAdapter.clear()
        spinnerSections.adapter = sectionsAdapter
        spinnerSections.isEnabled = false
    }

    private fun loadLines() {
        lifecycleScope.launch {
            try {
                val response: Response<List<LineResponse>> = apiService.getAllLines()
                if (response.isSuccessful) {
                    linesList = response.body() ?: emptyList()
                    updateLinesSpinner()

                    // предустановка сохранённой линии
                    selectSavedLineIntoUi()

                    updateCurrentSelectionLabels()
                    updateCurrentSessionLabels()
                } else {
                    toast("Ошибка загрузки линий: ${response.code()}")
                    isInitializing = false
                }
            } catch (e: Exception) {
                Log.e("SettingsActivity", "Ошибка загрузки линий", e)
                toast("Ошибка сети")
                isInitializing = false
            }
            updateSaveButtonState()
        }
    }

    private fun loadSections(lineId: Int) {
        lifecycleScope.launch {
            try {
                val response: Response<List<SectionResponse>> = apiService.getAllSections(lineId, true)
                if (response.isSuccessful) {
                    sectionsList = response.body() ?: emptyList()
                    updateSectionsSpinner()

                    // предустановка сохранённого участка
                    selectPendingSectionIntoUi()

                    isInitializing = false
                    updateCurrentSelectionLabels()
                } else {
                    toast("Ошибка загрузки участков: ${response.code()}")
                    isInitializing = false
                }
            } catch (e: Exception) {
                Log.e("SettingsActivity", "Ошибка загрузки участков", e)
                toast("Ошибка сети")
                isInitializing = false
            }
            updateSaveButtonState()
        }
    }

    private fun updateLinesSpinner() {
        linesAdapter.clear()
        if (linesList.isNotEmpty()) {
            linesList.forEach { linesAdapter.add(it.lineName) }
            spinnerLines.isEnabled = true
        } else {
            spinnerLines.isEnabled = false
        }
    }

    private fun updateSectionsSpinner() {
        sectionsAdapter.clear()
        if (sectionsList.isNotEmpty()) {
            sectionsList.forEach { sectionsAdapter.add(it.sectionName) }
            spinnerSections.isEnabled = true
        } else {
            spinnerSections.isEnabled = false
        }
    }

    // ── Базовые/текущие значения ─────────────────────────────────────────────
    private fun restoreBaselineFromPrefs() {
        val prefs = getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
        baselineLineId = prefs.getInt("selectedLineId", -1).takeIf { it != -1 }
        baselineSectionId = prefs.getInt("selectedSectionId", -1).takeIf { it != -1 }
    }

    private fun restorePendingFromSavedOrFallbacks() {
        val app = getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
        val user = getSharedPreferences("UserPrefs", Context.MODE_PRIVATE)

        var lineId: Int? = app.getInt("selectedLineId", -1).takeIf { it != -1 }
        var lineName: String? = app.getString("selectedLineName", null)
        var sectionId: Int? = app.getInt("selectedSectionId", -1).takeIf { it != -1 }
        var sectionName: String? = app.getString("selectedSectionName", null)

        if (lineId == null) lineId = user.getInt("lineId", -1).takeIf { it != -1 }
        if (sectionId == null) sectionId = user.getInt("sectionId", -1).takeIf { it != -1 }

        if (lineId == null) lineId = RetrofitClient.getSelectedLineId().takeIf { it != -1 }
        if (sectionId == null) sectionId = RetrofitClient.getSectionId().takeIf { it != -1 }

        pendingLineId = lineId
        pendingLineName = lineName
        pendingSectionId = sectionId
        pendingSectionName = sectionName
    }

    private fun selectSavedLineIntoUi() {
        val savedId = pendingLineId ?: run {
            isInitializing = false
            return
        }
        if (linesList.isEmpty()) {
            isInitializing = false
            return
        }
        val idx = linesList.indexOfFirst { it.id == savedId }
        if (idx >= 0) {
            spinnerLines.setSelection(idx, false)
            loadSections(savedId)
        } else {
            isInitializing = false
        }
    }

    private fun selectPendingSectionIntoUi() {
        val savedId = pendingSectionId ?: return
        if (sectionsList.isEmpty()) return
        val idx = sectionsList.indexOfFirst { it.id == savedId }
        if (idx >= 0) spinnerSections.setSelection(idx, false)
    }

    // ── Сохранение ────────────────────────────────────────────────────────────
    private fun onSaveClicked() {
        val lineId = pendingLineId
        val sectionId = pendingSectionId
        val lineName = pendingLineName
        val sectionName = pendingSectionName

        if (lineId == null || sectionId == null) {
            toast("Выберите линию и участок")
            return
        }

        persistSelectionToAppSettings(lineId, lineName, sectionId, sectionName)
        // Обновляем baseline → кнопка станет неактивной
        baselineLineId = lineId
        baselineSectionId = sectionId
        updateSaveButtonState()

        updateCurrentSelectionLabels()

        lifecycleScope.launch {
            try {
                val resp = apiService.getSessions(isActive = true, lineId = lineId)
                if (!resp.isSuccessful) {
                    toast("Ошибка проверки сессии: ${resp.code()}")
                    return@launch
                }
                val activeSessions = resp.body().orEmpty()
                val chosen = activeSessions.maxByOrNull { it.id }

                if (chosen == null) {
                    goToCreateSessionScreen()
                } else {
                    applyActiveSessionFromServer(chosen, lineId, sectionId)
                }
            } catch (e: Exception) {
                Log.e("SettingsActivity", "Session check failed", e)
                toast("Ошибка сети при проверке сессии")
            }
        }
    }

    private fun persistSelectionToAppSettings(
        lineId: Int,
        lineName: String?,
        sectionId: Int,
        sectionName: String?
    ) {
        val prefs = getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
        prefs.edit()
            .putInt("selectedLineId", lineId)
            .putString("selectedLineName", lineName)
            .putInt("selectedSectionId", sectionId)
            .putString("selectedSectionName", sectionName)
            .apply()
    }

    // ── Сессия: применение активной сессии с сервера и переход в окно ────────
    private suspend fun applyActiveSessionFromServer(
        session: SessionResponse,
        lineId: Int,
        sectionId: Int
    ) {
        var user = session.user
        if (user == null) {
            try {
                val usersResp = withContext(Dispatchers.IO) { apiService.getUsers() }
                if (usersResp.isSuccessful) {
                    user = usersResp.body()?.firstOrNull { it.id == session.userId }
                }
            } catch (_: Exception) {}
        }

        var shift: ShiftResponse? = null
        try {
            val shiftsResp = withContext(Dispatchers.IO) { apiService.getShifts(isActive = null) }
            if (shiftsResp.isSuccessful) {
                shift = shiftsResp.body()?.firstOrNull { it.id == session.shiftId }
            }
        } catch (_: Exception) {}

        val userId = user?.id ?: session.userId
        val userName = user?.fullName ?: user?.login ?: "User#$userId"
        val userLogin = user?.login ?: "login"
        val userRole = user?.role ?: "supervisor"

        sessionManager.saveSession(
            token = session.token,
            userId = userId,
            userName = userName,
            userLogin = userLogin,
            userRole = userRole,
            shiftId = session.shiftId,
            lineId = lineId,
            sectionId = sectionId
        )

        shift?.toShift()?.let { s ->
            val start = TimeUtils.normalizeToHHmm(s.startsAt)
            val end = TimeUtils.normalizeToHHmm(s.endsAt)
            sessionManager.setShiftWindow(start, end)
        }

        val userPrefs = getSharedPreferences("UserPrefs", Context.MODE_PRIVATE)
        userPrefs.edit()
            .putBoolean("isSessionActive", true)
            .putInt("lineId", lineId)
            .putInt("sectionId", sectionId)
            .putInt("supervisorId", userId)
            .putInt("shiftId", session.shiftId)
            .apply()

        updateCurrentSessionLabels()

        startActivity(
            Intent(this, MainWindowActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
            }
        )
        finish()
    }

    // ── Статусы/подписи ──────────────────────────────────────────────────────
    private fun updateCurrentSelectionLabels() {
        val prefs = getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
        val savedLineId = prefs.getInt("selectedLineId", -1).takeIf { it != -1 }
        val savedSectionId = prefs.getInt("selectedSectionId", -1).takeIf { it != -1 }
        var savedLineName = prefs.getString("selectedLineName", null)
        var savedSectionName = prefs.getString("selectedSectionName", null)

        if (savedLineName.isNullOrBlank() && savedLineId != null && linesList.isNotEmpty()) {
            savedLineName = linesList.firstOrNull { it.id == savedLineId }?.lineName
        }
        if (savedSectionName.isNullOrBlank() && savedSectionId != null && sectionsList.isNotEmpty()) {
            savedSectionName = sectionsList.firstOrNull { it.id == savedSectionId }?.sectionName
        }

        tvCurrentLine.text = savedLineName ?: "—"
        tvCurrentSection.text = savedSectionName ?: "—"
    }

    private fun updateCurrentSessionLabels() {
        val userName = getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
            .getString("session_user_name", null)
            ?: getSharedPreferences("UserPrefs", Context.MODE_PRIVATE)
                .getString("session_user_name", null)
            ?: "—"
        tvCurrentUser.text = userName

        val shiftId = sessionManager.getShiftId()
        if (shiftId == -1) {
            tvCurrentShift.text = "—"
            return
        }

        val start = sessionManager.getShiftStart()
        val end = sessionManager.getShiftEnd()
        if (!start.isNullOrBlank() && !end.isNullOrBlank()) {
            tvCurrentShift.text = "$start - $end"
            return
        }

        lifecycleScope.launch {
            try {
                val resp = apiService.getShifts(isActive = null)
                if (resp.isSuccessful) {
                    val s = resp.body()?.firstOrNull { it.id == shiftId }?.toShift()
                    if (s != null) {
                        val hhmm = "${TimeUtils.normalizeToHHmm(s.startsAt)} - ${TimeUtils.normalizeToHHmm(s.endsAt)}"
                        tvCurrentShift.text = hhmm
                    } else {
                        tvCurrentShift.text = "—"
                    }
                } else {
                    tvCurrentShift.text = "—"
                }
            } catch (_: Exception) {
                tvCurrentShift.text = "—"
            }
        }
    }

    // ── Кнопка «Сохранить» активна только если есть изменение и выбор валиден ─
    private fun updateSaveButtonState() {
        val valid = pendingLineId != null && pendingSectionId != null
        val changed = (pendingLineId != baselineLineId) || (pendingSectionId != baselineSectionId)
        btnSave.isEnabled = valid && changed
    }

    private fun goToCreateSessionScreen() {
        startActivity(
            Intent(this, MainActivity::class.java).apply {
                putExtra("from_settings", true)
            }
        )
        finish()
    }

    private fun toast(msg: String) = Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
}
