package com.example.golos_app

import android.content.Context
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.widget.*
import androidx.appcompat.app.AppCompatActivity
import java.net.URI

class AdminSettingsActivity : AppCompatActivity() {

    private lateinit var btnBack: ImageButton
    private lateinit var spinnerPolling: Spinner
    private lateinit var btnSave: Button

    // Card 1: текущие значения
    private lateinit var tvServerIpValue: TextView
    private lateinit var tvPollingHumanValue: TextView

    // Card 2: редактирование IP
    private lateinit var etServerIp: EditText

    private val pollingAdapter by lazy { ArrayAdapter<String>(this, android.R.layout.simple_spinner_item) }
    private val pollingMsValues = listOf(5_000L, 30_000L, 60_000L, 300_000L)

    // Базовые значения для определения изменений
    private var baselinePollingMs: Long = 60_000L
    private var baselineHost: String = ""
    private var currentPort: Int = 80

    private var isInitializing = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Жёсткий гейт
        val passed = AdminGateKeeper.verifyAndConsume(
            context = this,
            providedToken = intent.getStringExtra(EXTRA_ADMIN_TOKEN)
        )
        if (!passed) {
            Toast.makeText(this, "Требуется вход администратора", Toast.LENGTH_LONG).show()
            finish()
            return
        }

        setContentView(R.layout.admin_settings)

        // Views
        btnBack = findViewById(R.id.btnBack)
        spinnerPolling = findViewById(R.id.spinnerPolling)
        btnSave = findViewById(R.id.btnSaveAdmin)

        tvServerIpValue = findViewById(R.id.tvServerIpValue)
        tvPollingHumanValue = findViewById(R.id.tvPollingHumanValue)
        etServerIp = findViewById(R.id.etServerIp)

        btnBack.setOnClickListener { finish() }

        // Baseline: интервал
        baselinePollingMs = getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
            .getLong("session_poll_interval_ms", 60_000L)

        // Baseline: host/port из сохранённых настроек ConnectionManager
        val (savedHost, savedPort) = ConnectionManager.getSavedHostAndPort(this)
        baselineHost = savedHost ?: ""
        currentPort = savedPort ?: 8000
        etServerIp.setText(baselineHost)

        // Spinner
        pollingAdapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        spinnerPolling.adapter = pollingAdapter
        pollingAdapter.clear()
        pollingAdapter.addAll(listOf("5 секунд", "30 секунд", "1 минута", "5 минут"))

        val idx = pollingMsValues.indexOf(baselinePollingMs).takeIf { it >= 0 } ?: 2
        isInitializing = true
        spinnerPolling.setSelection(idx, false)
        isInitializing = false

        btnSave.isEnabled = false

        spinnerPolling.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent: AdapterView<*>?, v: android.view.View?, position: Int, id: Long) {
                if (isInitializing) return
                updateSaveButtonState()
            }
            override fun onNothingSelected(parent: AdapterView<*>?) {}
        }

        etServerIp.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                updateSaveButtonState()
            }
            override fun afterTextChanged(s: Editable?) {}
        })

        btnSave.setOnClickListener { onSaveClicked() }

        // Первичное заполнение карточки «Текущие значения»
        bindSummaryCard()
    }

    private fun onSaveClicked() {
        val selIdx = spinnerPolling.selectedItemPosition.coerceIn(0, pollingMsValues.lastIndex)
        val chosenMs = pollingMsValues[selIdx]
        val newHost = etServerIp.text?.toString()?.trim().orEmpty()

        if (newHost != baselineHost) {
            if (!isValidIPv4(newHost)) {
                Toast.makeText(this, "Некорректный IP адрес", Toast.LENGTH_LONG).show()
                return
            }
        }

        if (chosenMs != baselinePollingMs) {
            getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
                .edit()
                .putLong("session_poll_interval_ms", chosenMs)
                .apply()
            baselinePollingMs = chosenMs
        }

        if (newHost != baselineHost) {
            ConnectionManager.saveHostAndPort(this, newHost, currentPort)
            baselineHost = newHost
        }

        bindSummaryCard()
        updateSaveButtonState()

        Toast.makeText(this, "Настройки сохранены", Toast.LENGTH_SHORT).show()
        finish()
    }

    // «Текущие значения»
    private fun bindSummaryCard() {
        val (savedHost, _) = ConnectionManager.getSavedHostAndPort(this)
        tvServerIpValue.text = (savedHost ?: "").ifBlank { "—" }

        val ms = getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
            .getLong("session_poll_interval_ms", baselinePollingMs)
        tvPollingHumanValue.text = formatInterval(ms)
    }

    // ── Helpers ───────────────────────────────────────────────────────────────
    // Больше не парсим URL — работаем напрямую с сохранёнными host/port

    private fun formatInterval(ms: Long): String = when (ms) {
        5_000L -> "5 секунд"
        30_000L -> "30 секунд"
        60_000L -> "1 минута"
        300_000L -> "5 минут"
        else -> "${ms / 1000}s"
    }

    private fun isValidIPv4(ip: String): Boolean {
        val parts = ip.split(".")
        if (parts.size != 4) return false
        return parts.all {
            it.toIntOrNull()?.let { n -> n in 0..255 && !(it.length > 1 && it.startsWith("0")) } ?: false
        }
    }

    private fun updateSaveButtonState() {
        val selIdx = spinnerPolling.selectedItemPosition.coerceIn(0, pollingMsValues.lastIndex)
        val chosenMs = pollingMsValues[selIdx]
        val newHost = etServerIp.text?.toString()?.trim().orEmpty()

        val changedInterval = (chosenMs != baselinePollingMs)
        val changedHost = (newHost != baselineHost)

        btnSave.isEnabled = changedInterval || changedHost
    }

    companion object {
        const val EXTRA_ADMIN_TOKEN = "EXTRA_ADMIN_TOKEN"

        internal fun isValidIPv4(ip: String): Boolean {
            val parts = ip.split(".")
            if (parts.size != 4) return false
            return parts.all {
                it.toIntOrNull()?.let { n -> n in 0..255 && !(it.length > 1 && it.startsWith("0")) } ?: false
            }
        }
    }
}

internal object AdminGateKeeper {
    private const val PREFS = "AdminGate"
    private const val KEY_TOKEN = "token"
    private const val KEY_TS = "ts"
    internal const val VALID_WINDOW_MS = 2 * 60 * 1000L

    fun verifyAndConsume(
        context: Context,
        providedToken: String?,
        nowMs: Long = System.currentTimeMillis()
    ): Boolean {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val saved = prefs.getString(KEY_TOKEN, null)
        val ts = prefs.getLong(KEY_TS, 0L)
        val notExpired = nowMs - ts <= VALID_WINDOW_MS
        val ok = !providedToken.isNullOrEmpty() && !saved.isNullOrEmpty() && notExpired && providedToken == saved
        prefs.edit().remove(KEY_TOKEN).remove(KEY_TS).apply()
        return ok
    }
}
