package com.example.golos_app

import android.graphics.Color
import android.graphics.drawable.Drawable
import android.os.Bundle
import android.view.View
import android.view.animation.Animation
import android.view.animation.AnimationUtils
import android.widget.*
import androidx.appcompat.app.AppCompatActivity
import androidx.cardview.widget.CardView
import androidx.core.content.ContextCompat
import kotlinx.coroutines.*
import com.example.golos_app.com.example.golos_app.SessionManager

class ReleaseActivity : AppCompatActivity() {

    private lateinit var spinnerSku: Spinner
    private lateinit var etProduction: EditText
    private lateinit var etRejection: EditText
    private lateinit var btnSubmit: Button
    private lateinit var btnBack: ImageButton
    private lateinit var statusDialog: CardView

    private val apiService = RetrofitClient.createService(ApiService::class.java)
    private val sessionManager by lazy { SessionManager(this) }

    private var skuList: List<SkuResponse> = emptyList()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_release)

        spinnerSku = findViewById(R.id.spinnerSku)
        etProduction = findViewById(R.id.etProduction)
        etRejection = findViewById(R.id.etRejection)
        btnSubmit = findViewById(R.id.btnSubmit)
        btnBack = findViewById(R.id.btn_back)

        setupStatusDialog()
        btnBack.setOnClickListener { finish() }
        fetchSkus()

        btnSubmit.setOnClickListener {
            val pos = spinnerSku.selectedItemPosition
            if (pos < 0 || pos >= skuList.size) {
                showErrorDialog("Выберите SKU")
                return@setOnClickListener
            }

            val sku = skuList[pos]
            val production = etProduction.text.toString()
            val rejection = etRejection.text.toString()

            if (production.isBlank() || rejection.isBlank()) {
                showErrorDialog("Заполните все поля")
                return@setOnClickListener
            }

            // Жёстко проверяем, что в сессии есть всё необходимое
            val userId = sessionManager.getUserId()
            val shiftId = sessionManager.getShiftId()
            val lineId = sessionManager.getLineId()

            if (userId == -1) { showErrorDialog("Пользователь не найден (перевойдите в систему)"); return@setOnClickListener }
            if (shiftId == -1) { showErrorDialog("Смена не найдена (выберите смену)"); return@setOnClickListener }
            if (lineId == -1) { showErrorDialog("Линия не выбрана в настройках"); return@setOnClickListener }

            sendBoth(sku, production, rejection, userId, shiftId, lineId)
        }
    }

    private fun setupStatusDialog() {
        statusDialog = findViewById(R.id.statusCard)
        findViewById<Button>(R.id.btnOk).setOnClickListener { hideStatusDialog() }
    }

    private fun showStatusDialog(color: Int, icon: Drawable, message: String) {
        runOnUiThread {
            statusDialog.setCardBackgroundColor(color)
            findViewById<ImageView>(R.id.iconStatus).setImageDrawable(icon)
            findViewById<TextView>(R.id.txtStatusMessage).text = message

            val animation = AnimationUtils.loadAnimation(this, R.anim.slide_up)
            statusDialog.startAnimation(animation)
            statusDialog.visibility = View.VISIBLE
        }
    }

    private fun hideStatusDialog() {
        val animation = AnimationUtils.loadAnimation(this, R.anim.slide_down).apply {
            setAnimationListener(object : Animation.AnimationListener {
                override fun onAnimationStart(animation: Animation?) {}
                override fun onAnimationRepeat(animation: Animation?) {}
                override fun onAnimationEnd(animation: Animation?) {
                    statusDialog.visibility = View.GONE
                }
            })
        }
        statusDialog.startAnimation(animation)
    }

    private fun showErrorDialog(message: String) {
        val icon = ContextCompat.getDrawable(this, R.drawable.ic_error)!!
        showStatusDialog(Color.parseColor("#FF3737"), icon, message)
    }

    private fun fetchSkus() {
        // Берём line/section из SSOT (SessionManager через RetrofitClient), section всё ещё может лежать в настройках
        val lineId = RetrofitClient.getSelectedLineId()
        val sectionId = RetrofitClient.getSectionId()

        if (lineId == -1 || sectionId == -1) {
            showErrorDialog("Линия или участок не выбраны")
            return
        }

        CoroutineScope(Dispatchers.IO).launch {
            try {
                val response = apiService.getAllSkus(lineId = lineId, sectionId = sectionId)
                if (response.isSuccessful && response.body() != null) {
                    skuList = response.body()!!
                    withContext(Dispatchers.Main) {
                        val adapter = ArrayAdapter(
                            this@ReleaseActivity,
                            android.R.layout.simple_spinner_item,
                            skuList.map { it.name }
                        )
                        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
                        spinnerSku.adapter = adapter
                    }
                } else {
                    withContext(Dispatchers.Main) {
                        showErrorDialog("Ошибка загрузки SKU: ${response.code()}")
                    }
                }
            } catch (e: Exception) {
                withContext(Dispatchers.Main) {
                    showErrorDialog("Ошибка подключения: ${e.localizedMessage}")
                }
            }
        }
    }

    private fun sendBoth(
        sku: SkuResponse,
        production: String,
        rejection: String,
        supervisorId: Int,
        shiftId: Int,
        lineId: Int
    ) {
        CoroutineScope(Dispatchers.IO).launch {
            val sdf = java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", java.util.Locale.getDefault())
            sdf.timeZone = java.util.TimeZone.getTimeZone("UTC")
            val currentDateTime = sdf.format(java.util.Date())

            val prodData = ReleaseProductRequest(
                skuId = sku.id,
                lineId = lineId,
                supervisorId = supervisorId,
                quantity = production.toFloat(),
                type = "production",
                shift = shiftId,
                createdAt = currentDateTime,
                releaseDate = RetrofitClient.todayDate()
            )

            val rejData = ReleaseProductRequest(
                skuId = sku.id,
                lineId = lineId,
                supervisorId = supervisorId,
                quantity = rejection.toFloat(),
                type = "rejection",
                shift = shiftId,
                createdAt = currentDateTime,
                releaseDate = RetrofitClient.todayDate()
            )

            val prodResponse = async { apiService.releaseProduct(prodData) }
            val rejResponse = async { apiService.releaseProduct(rejData) }

            val prod = prodResponse.await()
            val rej = rejResponse.await()

            withContext(Dispatchers.Main) {
                if (prod.isSuccessful && rej.isSuccessful) {
                    val icon = ContextCompat.getDrawable(this@ReleaseActivity, R.drawable.ic_success)!!
                    showStatusDialog(
                        Color.parseColor("#C6F432"),
                        icon,
                        "✅ Данные по выработке и отбраковке успешно внесены"
                    )
                } else {
                    val errors = listOfNotNull(
                        if (!prod.isSuccessful) "Выработка: ${prod.errorBody()?.string()}" else null,
                        if (!rej.isSuccessful) "Отбраковка: ${rej.errorBody()?.string()}" else null
                    ).joinToString("\n")
                    showErrorDialog("Ошибка:\n$errors")
                }
            }
        }
    }
}
