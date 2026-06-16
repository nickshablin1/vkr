package com.example.golos_app

import android.Manifest
import android.content.ContentValues.TAG
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.graphics.Color
import android.graphics.drawable.Drawable
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Bundle
import android.util.Log
import android.view.View
import android.view.animation.Animation
import android.view.animation.AnimationUtils
import android.widget.*
import androidx.appcompat.app.AppCompatActivity
import androidx.cardview.widget.CardView
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.vectordrawable.graphics.drawable.Animatable2Compat
import coil.ImageLoader
import coil.decode.GifDecoder
import coil.request.ImageRequest
import com.google.android.material.button.MaterialButton
import kotlinx.coroutines.*
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import retrofit2.Response
import java.io.*
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.text.SimpleDateFormat
import java.util.*
import java.util.concurrent.TimeUnit
import android.content.pm.PackageManager
import java.io.FileInputStream
import java.util.Calendar
import android.os.Handler
import android.widget.Toast
import android.os.Looper
import android.view.MotionEvent
import androidx.lifecycle.lifecycleScope
import com.example.golos_app.com.example.golos_app.SessionManager
import java.time.LocalTime
import java.time.format.DateTimeFormatter

class MainWindowActivity : AppCompatActivity() {

    companion object {
        private const val TAG = "MainWindowActivity"
        private const val REQUEST_AUDIO_PERMISSION_CODE = 101
        private const val CHECK_SHIFT_INTERVAL = 60_000L
    }

    // UI
    private lateinit var gifView: ImageView
    private lateinit var btnControl: MaterialButton
    private lateinit var textInstruction: TextView
    private lateinit var textSpeaking: TextView
    private lateinit var btnLeft: MaterialButton
    private lateinit var btnRight: MaterialButton
    private lateinit var btnNotes: MaterialButton
    private lateinit var spinnerSku: Spinner
    private lateinit var statusDialog: CardView
    private lateinit var btnSettings: ImageButton

    // Audio
    private var audioRecord: AudioRecord? = null
    private var isRecording = false
    private var recordingThread: Thread? = null
    private var tempFile: File? = null
    private val tempFiles = mutableListOf<File>()
    private var isPaused = false

    private var isSessionEnding = false

    // UI helpers
    private var gifAnimatable: Animatable2Compat? = null
    private lateinit var imageLoader: ImageLoader
    private lateinit var sharedPreferences: SharedPreferences
    private var dotAnimationJob: Job? = null
    private var statusCheckJob: Job? = null
    private var isUiBlocked = false
    private val dotSequence = listOf("", ".", "..", "...")

    private val apiService by lazy {
        RetrofitClient.createService(ApiService::class.java)
    }

    private val sessionManager by lazy { SessionManager(this) }

    private val handler = Handler(Looper.getMainLooper())
    private val shiftCheckHandler = Handler(Looper.getMainLooper())

    private val shiftCheckRunnable = object : Runnable {
        override fun run() {
            Log.d(TAG, "shiftCheckRunnable выполняется")
            checkShiftValidity()
            shiftCheckHandler.postDelayed(this, CHECK_SHIFT_INTERVAL)
        }
    }

    // Audio config
    private val sampleRate = 16000
    private val channelConfig = AudioFormat.CHANNEL_IN_MONO
    private val audioFormat = AudioFormat.ENCODING_PCM_16BIT
    private val bufferSize by lazy {
        maxOf(AudioRecord.getMinBufferSize(sampleRate, channelConfig, audioFormat), 4000)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main_window)
        sharedPreferences = getSharedPreferences("UserPrefs", MODE_PRIVATE)

        setupSharedPreferences()

        // Инициализируем SessionManager как SSOT
        // Если смена уже не сохранена — подтянем
        val hasShiftBounds = sharedPreferences.contains("shift_start") &&
                sharedPreferences.contains("shift_end")
        if (!hasShiftBounds) {
            loadActiveShiftAndSave()
        }

        checkShiftValidity()
        setupViews()
        setupStatusDialog()
        initializeGifLoader()
        setupButtonListeners()
        setupSkuSpinner()
        startInitialAnimation()
        setupSettingsButton()
        checkSessionValidity()
        shiftCheckHandler.post(shiftCheckRunnable)
    }

    private fun checkSessionValidity() {
        if (!sessionManager.isSessionValid() && sessionManager.isLoggedIn()) {
            showSessionExpiredDialog()
        }
    }

    private fun showSessionExpiredDialog() {
        androidx.appcompat.app.AlertDialog.Builder(this)
            .setTitle("Сессия истекла")
            .setMessage("Ваша сессия истекла. Необходимо войти снова.")
            .setCancelable(false)
            .setPositiveButton("OK") { _, _ ->
                logoutExpiredSession()
            }
            .show()
    }

    // Сессия истекла (диалог → выходим)
    private fun logoutExpiredSession() {
        if (isSessionEnding) return
        isSessionEnding = true

        sessionManager.closeSessionAndLogout {
            shiftCheckHandler.removeCallbacks(shiftCheckRunnable)
            statusCheckJob?.cancel()
            dotAnimationJob?.cancel()
            navigateToLogin()
        }
    }

    private fun navigateToLogin() {
        val intent = Intent(this, MainActivity::class.java)
        intent.flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
        startActivity(intent)
        finish()
    }

    // ─────────────────────────────────────────────────────────────
    // SKU SPINNER
    // ─────────────────────────────────────────────────────────────
    private fun setupSkuSpinner() {
        spinnerSku = findViewById(R.id.spinnerSku)
        val tempAdapter = ArrayAdapter.createFromResource(
            this,
            R.array.sample_skus,
            android.R.layout.simple_spinner_item
        ).apply {
            setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        }
        spinnerSku.adapter = tempAdapter
        loadSkus()
    }

    private fun loadSkus() {
        val lineId = sessionManager.getLineId()
        val sectionId = sessionManager.getSectionId()

        if (lineId == -1 || sectionId == -1) {
            Log.w("SKU", "Line or section not selected")
            return
        }

        CoroutineScope(Dispatchers.IO).launch {
            try {
                val response = RetrofitClient.createService(ApiService::class.java)
                    .getAllSkus(lineId = lineId, sectionId = sectionId)

                if (response.isSuccessful) {
                    val skus = response.body() ?: emptyList()
                    withContext(Dispatchers.Main) { setupSkuAdapter(skus) }
                } else {
                    Log.e("SKU", "Server error: ${response.code()}")
                }
            } catch (e: Exception) {
                Log.e("SKU", "Network error", e)
            }
        }
    }

    private fun setupSkuAdapter(skus: List<SkuResponse>) {
        val adapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, skus.map { it.name })
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        spinnerSku.adapter = adapter
        spinnerSku.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(p: AdapterView<*>?, v: View?, pos: Int, id: Long) {
                sharedPreferences.edit()
                    .putInt("selectedSkuId", skus[pos].id)
                    .putString("selectedSkuName", skus[pos].name)
                    .apply()
            }

            override fun onNothingSelected(p: AdapterView<*>?) {
                sharedPreferences.edit().remove("selectedSkuId").remove("selectedSkuName").apply()
            }
        }
        val savedSkuId = sharedPreferences.getInt("selectedSkuId", -1)
        val idx = skus.indexOfFirst { it.id == savedSkuId }
        if (idx != -1) spinnerSku.setSelection(idx)
    }

    private fun showSideButtons() {
        btnLeft.visibility = View.VISIBLE
        btnRight.visibility = View.VISIBLE
        btnLeft.animate().alpha(1f).translationX(0f).setDuration(400).start()
        btnRight.animate().alpha(1f).translationX(0f).setDuration(400).start()
    }

    private fun hideSideButtons() {
        btnLeft.animate().alpha(0f).translationX(-150f).setDuration(300).withEndAction {
            btnLeft.visibility = View.GONE
        }.start()
        btnRight.animate().alpha(0f).translationX(150f).setDuration(300).withEndAction {
            btnRight.visibility = View.GONE
        }.start()
    }

    // ─────────────────────────────────────────────────────────────
    // STATUS DIALOG
    // ─────────────────────────────────────────────────────────────
    private fun setupStatusDialog() {
        statusDialog = findViewById(R.id.statusCard)
        statusDialog.findViewById<Button>(R.id.btnOk).setOnClickListener { hideStatusDialog() }
    }

    internal fun showStatusDialog(color: Int, icon: Drawable, message: String) {
        runOnUiThread {
            isUiBlocked = true
            blockAllClicks(true)
            statusDialog.setCardBackgroundColor(color)
            statusDialog.findViewById<ImageView>(R.id.iconStatus).setImageDrawable(icon)
            statusDialog.findViewById<TextView>(R.id.txtStatusMessage).text = message
            val anim = AnimationUtils.loadAnimation(this, R.anim.slide_up)
            statusDialog.startAnimation(anim)
            statusDialog.visibility = View.VISIBLE
        }
    }

    fun showErrorDialog(
        message: String,
        color: Int = Color.parseColor("#FF3737"),
        icon: Drawable = ContextCompat.getDrawable(this, R.drawable.ic_error)!!
    ) = showStatusDialog(color, icon, message)

    private fun hideStatusDialog() {
        val anim = AnimationUtils.loadAnimation(this, R.anim.slide_down).apply {
            setAnimationListener(object : Animation.AnimationListener {
                override fun onAnimationEnd(a: Animation?) {
                    statusDialog.visibility = View.GONE
                    isUiBlocked = false
                    blockAllClicks(false)
                }
                override fun onAnimationStart(a: Animation?) {}
                override fun onAnimationRepeat(a: Animation?) {}
            })
        }
        statusDialog.startAnimation(anim)
    }

    private fun blockAllClicks(block: Boolean) {
        btnControl.isEnabled = !block
        btnLeft.isEnabled = !block
        btnRight.isEnabled = !block
        btnNotes.isEnabled = !block
        spinnerSku.isEnabled = !block
    }

    // ─────────────────────────────────────────────────────────────
    // VIEWS & LISTENERS
    // ─────────────────────────────────────────────────────────────
    private fun setupViews() {
        gifView = findViewById(R.id.gifView)
        btnControl = findViewById(R.id.btnControl)
        textInstruction = findViewById(R.id.textInstruction)
        textSpeaking = findViewById(R.id.textSpeaking)
        btnLeft = findViewById(R.id.btnLeft)
        btnRight = findViewById(R.id.btnRight)
        btnNotes = findViewById(R.id.btnNotes)
        btnSettings = findViewById(R.id.btnSettings)

        btnLeft.visibility = View.GONE
        btnRight.visibility = View.GONE
        btnLeft.alpha = 0f
        btnRight.alpha = 0f

        findViewById<Button>(R.id.btnRelease).setOnClickListener {
            startActivity(Intent(this, ReleaseActivity::class.java))
        }

        textInstruction.visibility = View.VISIBLE
        textSpeaking.visibility = View.GONE
    }

    private fun setupSettingsButton() {
        btnSettings.setOnClickListener {
            val intent = Intent(this, SettingsActivity::class.java)
            startActivity(intent)
        }
        btnSettings.visibility = View.VISIBLE
    }

    private fun setupSharedPreferences() {
        sharedPreferences = getSharedPreferences("UserPrefs", MODE_PRIVATE)
    }

    private fun initializeGifLoader() {
        imageLoader = ImageLoader.Builder(this)
            .components { add(GifDecoder.Factory()) }
            .build()
        loadGif()
    }

    private fun loadGif() {
        CoroutineScope(Dispatchers.Main).launch {
            ImageRequest.Builder(this@MainWindowActivity)
                .data(R.drawable.recording)
                .target { drawable ->
                    gifView.setImageDrawable(drawable)
                    (drawable as? Animatable2Compat)?.let {
                        gifAnimatable = it
                        if (isRecording) it.start() else it.stop()
                    }
                }
                .build()
                .let { imageLoader.execute(it) }
        }
    }

    private fun setupButtonListeners() {
        btnControl.setOnClickListener {
            if (!isRecording) startRecording() else pauseRecording()
        }
        btnLeft.setOnClickListener {
            cancelRecording()
            hideSideButtons()
        }
        btnRight.setOnClickListener {
            stopAndSaveRecording()
            hideSideButtons()
        }
        btnNotes.setOnClickListener { startActivity(Intent(this, TasksActivity::class.java)) }
    }

    // ─────────────────────────────────────────────────────────────
    // RECORDING LOGIC
    // ─────────────────────────────────────────────────────────────
    private fun startRecording() {
        if (isPaused) {
            if (checkPermission()) {
                isPaused = false
                initializeAudioRecorder()
                startRecordingThread()
                updateInterface()
                showSideButtons()
                startDotBlinking()
                return
            } else {
                requestPermission()
                return
            }
        }

        if (checkPermission()) {
            try {
                initializeAudioRecorder()
                if (isRecording) {
                    startRecordingThread()
                    updateInterface()
                    showSideButtons()
                    startDotBlinking()
                }
            } catch (e: Exception) {
                showToast("Ошибка начала записи")
            }
        } else {
            requestPermission()
        }
    }

    private fun initializeAudioRecorder() {
        try {
            if (!checkPermission()) {
                showToast("Требуется разрешение на запись аудио")
                return
            }
            tempFile = File.createTempFile("audio_temp", ".raw", cacheDir)
            audioRecord = AudioRecord(
                MediaRecorder.AudioSource.MIC,
                sampleRate,
                channelConfig,
                audioFormat,
                bufferSize
            ).apply {
                if (state == AudioRecord.STATE_INITIALIZED) {
                    startRecording()
                    isRecording = true
                } else {
                    release()
                    throw IllegalStateException("AudioRecord init failed")
                }
            }
        } catch (_: Exception) {
            showToast("Ошибка запуска записи")
            cleanupResources()
        }
    }

    private fun startRecordingThread() {
        recordingThread = Thread {
            val buffer = ByteArray(bufferSize)
            FileOutputStream(tempFile).use { out ->
                while (isRecording) {
                    val read = audioRecord?.read(buffer, 0, bufferSize) ?: 0
                    if (read > 0) out.write(buffer, 0, read)
                }
            }
        }.apply { start() }
    }

    private fun stopAndSaveRecording() {
        gifAnimatable?.stop()
        isRecording = false
        isPaused = false
        audioRecord?.apply { stop(); release() }
        audioRecord = null
        recordingThread?.interrupt()
        recordingThread = null
        tempFile?.let { tempFiles.add(it); tempFile = null }

        hideSideButtons()

        if (tempFiles.isNotEmpty()) {
            try {
                val merged = File.createTempFile("audio_merged", ".raw", cacheDir)
                mergeRawFiles(merged)
                val wavData = convertToWavInMemory(merged)
                val wavFile = File.createTempFile("audio_final", ".wav", cacheDir)
                FileOutputStream(wavFile).use { it.write(wavData) }

                // ЕДИНЫЙ ИСТОЧНИК: userId (supervisor) берём из SessionManager
                val supervisorId = sessionManager.getUserId()
                if (supervisorId != -1) {
                    sendAudioToServer(wavFile, supervisorId)
                    btnControl.isEnabled = false
                    btnControl.postDelayed({ if (!isUiBlocked) btnControl.isEnabled = true }, 7000)
                } else {
                    showToast("Ошибка: ID пользователя не найден, войдите снова")
                    btnControl.isEnabled = true
                }
            } catch (_: Exception) {
                showToast("Ошибка обработки записи")
            } finally {
                cleanupTempFiles()
            }
        }
        updateInterface()
    }

    private fun cancelRecording() {
        gifAnimatable?.stop()
        isRecording = false
        isPaused = false
        audioRecord?.apply { stop(); release() }
        audioRecord = null
        tempFile?.delete()
        tempFile = null
        cleanupTempFiles()
        hideSideButtons()
        updateInterface()
        showToast("Запись отменена")
    }

    private fun pauseRecording() {
        if (!isRecording) return
        isRecording = false
        isPaused = true
        audioRecord?.stop()
        recordingThread?.interrupt()
        try { recordingThread?.join() } catch (_: Exception) {}
        recordingThread = null
        tempFile?.let { tempFiles.add(it); tempFile = null }
        showToast("Запись приостановлена")
        updateInterface()
    }

    private fun cleanupResources() {
        isRecording = false
        audioRecord?.release()
        audioRecord = null
        tempFile?.delete()
        tempFile = null
    }

    private fun mergeRawFiles(outputFile: File) {
        FileOutputStream(outputFile).use { out ->
            tempFiles.forEach { file ->
                FileInputStream(file).use { inp ->
                    val buffer = ByteArray(1024)
                    var bytesRead: Int
                    while (inp.read(buffer).also { bytesRead = it } != -1) {
                        out.write(buffer, 0, bytesRead)
                    }
                }
            }
        }
    }

    private fun convertToWavInMemory(rawFile: File): ByteArray {
        val rawData = rawFile.readBytes()
        val header = createWavHeader(rawData.size)
        return header + rawData
    }

    private fun createWavHeader(dataSize: Int): ByteArray {
        val byteRate = sampleRate * 2
        val blockAlign = 2
        return ByteArray(44).apply {
            System.arraycopy("RIFF".toByteArray(), 0, this, 0, 4)
            ByteBuffer.wrap(this, 4, 4).order(ByteOrder.LITTLE_ENDIAN).putInt(36 + dataSize)
            System.arraycopy("WAVEfmt ".toByteArray(), 0, this, 8, 8)
            ByteBuffer.wrap(this, 16, 4).order(ByteOrder.LITTLE_ENDIAN).putInt(16)
            ByteBuffer.wrap(this, 20, 2).order(ByteOrder.LITTLE_ENDIAN).putShort(1)
            ByteBuffer.wrap(this, 22, 2).order(ByteOrder.LITTLE_ENDIAN).putShort(1)
            ByteBuffer.wrap(this, 24, 4).order(ByteOrder.LITTLE_ENDIAN).putInt(sampleRate)
            ByteBuffer.wrap(this, 28, 4).order(ByteOrder.LITTLE_ENDIAN).putInt(byteRate)
            ByteBuffer.wrap(this, 32, 2).order(ByteOrder.LITTLE_ENDIAN).putShort(blockAlign.toShort())
            ByteBuffer.wrap(this, 34, 2).order(ByteOrder.LITTLE_ENDIAN).putShort(16)
            System.arraycopy("data".toByteArray(), 0, this, 36, 4)
            ByteBuffer.wrap(this, 40, 4).order(ByteOrder.LITTLE_ENDIAN).putInt(dataSize)
        }
    }

    private fun cleanupTempFiles() {
        tempFiles.forEach { it.delete() }
        tempFiles.clear()
        tempFile?.delete()
        tempFile = null
    }

    // ─────────────────────────────────────────────────────────────
    // SERVER / POLLING
    // ─────────────────────────────────────────────────────────────
    private fun sendAudioToServer(file: File, supervisorId: Int) {
        val sdf = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS", Locale.getDefault()).apply {
            timeZone = TimeZone.getTimeZone("Europe/Moscow")
        }
        val currentDateTime = sdf.format(Date())

        CoroutineScope(Dispatchers.IO).launch {
            try {
                // Проверяем базовые параметры из SSOT
                val lineId = sessionManager.getLineId()
                val skuId  = sharedPreferences.getInt("selectedSkuId", -1)

                if (lineId == -1 || skuId == -1) {
                    withContext(Dispatchers.Main) {
                        showErrorDialog("Ошибка: линия или SKU не выбраны")
                    }
                    return@launch
                }

                if (!file.exists() || file.length() == 0L) {
                    withContext(Dispatchers.Main) {
                        showErrorDialog("Файл записи пустой или отсутствует")
                    }
                    return@launch
                }
                // Пытаемся отправить немедленно через приоритетный метод (priority=true)
                val requestBody = file.asRequestBody("audio/wav".toMediaTypeOrNull())
                val audioPart = MultipartBody.Part.createFormData(
                    "audio_file",
                    "recording_${System.currentTimeMillis()}.wav",
                    requestBody
                )
                val response = RetrofitClient.createService(ApiService::class.java).createTaskPriority(
                    taskCreationDatetime = currentDateTime.toRequestBody("text/plain".toMediaTypeOrNull()),
                    supervisorId         = supervisorId.toString().toRequestBody("text/plain".toMediaTypeOrNull()),
                    lineId               = lineId.toString().toRequestBody("text/plain".toMediaTypeOrNull()),
                    skuId                = skuId.toString().toRequestBody("text/plain".toMediaTypeOrNull()),
                    priority             = "true".toRequestBody("text/plain".toMediaTypeOrNull()),
                    audioFile            = audioPart
                )

                withContext(Dispatchers.Main) {
                    when {
                        response.isSuccessful && response.body() != null -> {
                            val taskId = response.body()!!.task_id
                            val saved = sharedPreferences
                                .getStringSet("saved_tasks", mutableSetOf())!!
                                .toMutableSet()
                            saved.add(taskId)
                            sharedPreferences.edit()
                                .putStringSet("saved_tasks", saved)
                                .apply()

                            sendBroadcast(
                                Intent("TASK_UPDATED").apply { putExtra("task_id", taskId) }
                            )

                            showToast("Задача #$taskId создана")
                            startStatusPolling(taskId)
                        }
                        response.code() == 422 -> {
                            val error = parseValidationError(response.errorBody()?.string())
                            showErrorDialog("Ошибка валидации:\n$error")
                        }
                        else -> {
                            val msg = when (response.code()) {
                                500 -> "Внутренняя ошибка сервера"
                                404 -> "Ресурс не найден"
                                401 -> "Ошибка авторизации"
                                else -> "Неизвестная ошибка (${response.code()})"
                            }
                            showErrorDialog(msg)
                        }
                    }
                }
            } catch (e: IOException) {
                // Сервер недоступен → кладём в файловую очередь и запускаем воркер
                val lineId = sessionManager.getLineId()
                val skuId  = sharedPreferences.getInt("selectedSkuId", -1)
                val id = TaskUploadQueue.enqueue(
                    this@MainWindowActivity,
                    file,
                    TaskCreatePayload(
                        taskCreationDatetime = currentDateTime,
                        supervisorId = supervisorId,
                        lineId = lineId,
                        skuId = skuId
                    )
                )
                withContext(Dispatchers.Main) {
                    showQueueNotification()
                    TaskUploadWorker.scheduleEvery10m(this@MainWindowActivity)
                }
            } catch (e: Exception) {
                withContext(Dispatchers.Main) {
                    showErrorDialog("Неизвестная ошибка: ${e.localizedMessage}")
                }
            } finally {
                try { file.delete() } catch (_: SecurityException) {}
            }
        }
    }

    private fun parseValidationError(errorBody: String?): String {
        return try {
            val json = JSONObject(errorBody.orEmpty())
            val details = json.getJSONArray("detail")
            buildString {
                for (i in 0 until details.length()) {
                    val detail = details.getJSONObject(i)
                    append("• ${detail.getString("msg")}\n")
                }
            }.trim()
        } catch (_: Exception) {
            "Не удалось прочитать ошибку: ${errorBody?.take(200)}"
        }
    }

    private fun startStatusPolling(taskId: String) {
        statusCheckJob?.cancel()
        statusCheckJob = CoroutineScope(Dispatchers.IO).launch {
            val maxAttempts = 60
            var attempts = 0
            while (attempts < maxAttempts) {
                delay(5000)
                attempts++
                try {
                    val resp = RetrofitClient.createService(ApiService::class.java)
                        .getTaskByUuid(taskId.lowercase(Locale.ENGLISH))

                    if (resp.isSuccessful && resp.body() != null) {
                        val task = resp.body()!!
                        when (task.status) {
                            "ERROR" -> {
                                withContext(Dispatchers.Main) {
                                    showErrorDialog("Ошибка обработки записи на сервере")
                                }
                                return@launch
                            }
                            "PARSED" -> {
                                val saved = sharedPreferences
                                    .getStringSet("saved_tasks", mutableSetOf())!!
                                    .toMutableSet()
                                saved.add(task.uuid)
                                sharedPreferences.edit()
                                    .putStringSet("saved_tasks", saved)
                                    .apply()

                                withContext(Dispatchers.Main) {
                                    showSuccessNotification(task)
                                }

                                sendBroadcast(
                                    Intent("TASK_UPDATED").apply {
                                        putExtra("task_id", task.uuid)
                                    }
                                )
                                return@launch
                            }
                        }
                    }
                } catch (e: Exception) {
                    Log.e("Polling", "Polling error", e)
                }
            }
            withContext(Dispatchers.Main) {
                showErrorDialog("Превышено время ожидания обработки")
            }
        }
    }

    private fun showSuccessNotification(task: TaskStatusResponse) {
        val message = buildString {
            append("✅ Запись успешно обработана\n\n")
            append("Время: ${task.equipmentFailureTime ?: "Н/Д"}\n")
            append("Информация: ${task.equipmentFailureInfo ?: "Н/Д"}\n")
            append("Причина: ${task.equipmentFailureReason ?: "Н/Д"}\n")
            append("Текст: ${task.equipmentFailureRawText?.take(50) ?: "Н/Д"}...\n")
            append("Исправленный: ${task.equipmentFailureCorrectedText?.take(50) ?: "Н/Д"}...")
        }
        val icon = ContextCompat.getDrawable(this, R.drawable.ic_success)!!.apply { setTint(Color.BLACK) }
        showStatusDialog(Color.parseColor("#C6F432"), icon, message)
    }

    private fun showQueueNotification() {
        val message = buildString {
            append("Сервер недоступен.\n\n")
            append("⏳ Запрос поставлен в очередь\n\n")
            append("Возвращайтесь к работе\n")
        }
        val icon = ContextCompat.getDrawable(this, R.drawable.ic_success)!!.apply { setTint(Color.BLACK) }
        showStatusDialog(Color.parseColor("#FFEB3B"), icon, message)
    }

    // ─────────────────────────────────────────────────────────────
    // ANIMATIONS / UI HELPERS
    // ─────────────────────────────────────────────────────────────
    private fun updateInterface() {
        runOnUiThread {
            btnControl.icon = ContextCompat.getDrawable(
                this,
                if (isRecording) R.drawable.ic_pause else R.drawable.ic_play
            )
            if (isRecording) {
                gifAnimatable?.start()
                hideInstructionWithAnimation { showSpeakingAnimation() }
                showSideButtons()
            } else {
                gifAnimatable?.stop()
                hideSpeakingAnimation { showInstructionWithAnimation() }
                if (!isPaused) {
                    hideSideButtons()
                }
            }
        }
    }

    private fun startInitialAnimation() =
        textInstruction.animate().alpha(1f).setDuration(1500).setStartDelay(500).start()

    private fun hideInstructionWithAnimation(onEnd: () -> Unit) =
        textInstruction.animate().alpha(0f).setDuration(800).withEndAction {
            textInstruction.visibility = View.GONE
            onEnd()
        }.start()

    private fun showInstructionWithAnimation() {
        textInstruction.alpha = 0f
        textInstruction.visibility = View.VISIBLE
        textInstruction.animate().alpha(1f).setDuration(800).start()
    }

    private fun showSpeakingAnimation() {
        textSpeaking.alpha = 0f
        textSpeaking.visibility = View.VISIBLE
        textSpeaking.animate().alpha(1f).setDuration(800).start()
    }

    private fun startDotBlinking() {
        var step = 0
        dotAnimationJob = CoroutineScope(Dispatchers.Main).launch {
            while (isRecording) {
                textSpeaking.text = "Скажите время и информацию о поломке${dotSequence[step]}"
                step = (step + 1) % dotSequence.size
                delay(700)
            }
        }
    }

    private fun hideSpeakingAnimation(onEnd: () -> Unit) =
        textSpeaking.animate().alpha(0f).setDuration(800).withEndAction {
            textSpeaking.visibility = View.GONE
            dotAnimationJob?.cancel()
            onEnd()
        }.start()

    // ─────────────────────────────────────────────────────────────
    // PERMISSIONS
    // ─────────────────────────────────────────────────────────────
    private fun checkPermission() = ContextCompat.checkSelfPermission(
        this,
        Manifest.permission.RECORD_AUDIO
    ) == PackageManager.PERMISSION_GRANTED

    private fun requestPermission() = ActivityCompat.requestPermissions(
        this,
        arrayOf(Manifest.permission.RECORD_AUDIO),
        REQUEST_AUDIO_PERMISSION_CODE
    )

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQUEST_AUDIO_PERMISSION_CODE && grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            startRecording()
        } else {
            showToast("Разрешение на запись аудио не предоставлено")
        }
    }

    private fun saveCurrentShift(shift: ShiftResponse) {
        // Окно смены храним в SSOT + дублируем в UserPrefs (совместимость)
        val startHHmm = convertTimeFormat(shift.startsAt)
        val endHHmm = convertTimeFormat(shift.endsAt)
        sessionManager.setShiftWindow(startHHmm, endHHmm)

        // Для лога
        Log.d(TAG, "Смена сохранена: ID=${shift.id}, $startHHmm - $endHHmm, Active=${shift.isActive}")
    }

    private fun showToast(msg: String) = Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()

    private fun checkShiftValidity() {
        val shiftStart = sessionManager.getShiftStart()
        val shiftEnd = sessionManager.getShiftEnd()

        if (shiftStart == null || shiftEnd == null) {
            Log.d(TAG, "Данные о смене не найдены, завершаем сессию")
            endSessionAndReturnToMain()
            return
        }

        Log.d(TAG, "Проверка смены: $shiftStart - $shiftEnd")

        if (isTimeOutsideShift(shiftStart, shiftEnd)) {
            Log.d(TAG, "Текущее время вне смены, завершаем сессию")
            endSessionAndReturnToMain()
        } else {
            Log.d(TAG, "Смена активна")
        }
    }

    private fun convertTimeFormat(timeString: String): String {
        return if (timeString.length == 8 && timeString.contains(':')) {
            timeString.substring(0, 5)
        } else timeString
    }

    private fun isTimeOutsideShift(startTime: String, endTime: String): Boolean {
        return try {
            val start = com.example.golos_app.util.TimeUtils.parseFlexible(startTime)
            val end   = com.example.golos_app.util.TimeUtils.parseFlexible(endTime)
            val now   = java.time.LocalTime.now()

            if (start.isBefore(end)) {
                now.isBefore(start) || now.isAfter(end)
            } else {
                now.isBefore(start) && now.isAfter(end)
            }
        } catch (e: Exception) {
            Log.e(TAG, "Shift parse error", e)
            false
        }
    }

    private fun parseTimeFromApi(timeString: String): LocalTime {
        return try {
            val t = if (timeString.length >= 5) timeString.substring(0, 5) else timeString
            LocalTime.parse(t, DateTimeFormatter.ofPattern("HH:mm"))
        } catch (e: Exception) {
            Log.e(TAG, "Ошибка парсинга времени: $timeString"); LocalTime.MIDNIGHT
        }
    }

    private fun endSessionAndReturnToMain() {
        if (isSessionEnding) return
        isSessionEnding = true

        sessionManager.closeSessionAndLogout {
            shiftCheckHandler.removeCallbacks(shiftCheckRunnable)
            statusCheckJob?.cancel()
            dotAnimationJob?.cancel()

            val intent = Intent(this@MainWindowActivity, MainActivity::class.java).apply {
                flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
            }
            startActivity(intent)
            finish()
        }
    }

    private fun deactivateAndGoHome() {
        if (isSessionEnding) return
        isSessionEnding = true

        sessionManager.closeSessionAndLogout {
            shiftCheckHandler.removeCallbacks(shiftCheckRunnable)
            statusCheckJob?.cancel()
            dotAnimationJob?.cancel()

            val intent = Intent(this@MainWindowActivity, MainActivity::class.java).apply {
                flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
            }
            startActivity(intent)
            finish()
        }
    }

    private fun loadActiveShiftAndSave() {
        lifecycleScope.launch(Dispatchers.IO) {
            try {
                val sessionShiftId = sessionManager.getShiftId()
                if (sessionShiftId == -1) {
                    Log.w(TAG, "Shift ID не найден в сессии")
                    return@launch
                }

                val response = apiService.getShifts(isActive = true)
                if (response.isSuccessful) {
                    val shifts = response.body()
                    if (!shifts.isNullOrEmpty()) {
                        val currentShift = shifts.find { it.id == sessionShiftId } ?: shifts[0]
                        saveCurrentShift(currentShift)
                        Log.d(TAG, "Текущая смена сохранена: ${currentShift.startsAt} - ${currentShift.endsAt}")
                    } else {
                        Log.w(TAG, "Активных смен не найдено")
                    }
                } else {
                    Log.e(TAG, "Ошибка загрузки смен: ${response.code()}")
                }
            } catch (e: Exception) {
                Log.e(TAG, "Ошибка при загрузке смен", e)
            }
        }
    }

    override fun onDestroy() {
        shiftCheckHandler.removeCallbacks(shiftCheckRunnable)
        gifAnimatable?.stop()
        audioRecord?.release()
        recordingThread?.interrupt()
        dotAnimationJob?.cancel()
        statusCheckJob?.cancel()
        imageLoader.shutdown()
        super.onDestroy()
    }
}
