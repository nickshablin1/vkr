package com.example.golos_app

import android.content.Intent
import android.os.Bundle
import android.util.Log
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch

class SplashActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // setContentView(R.layout.activity_splash) // по желанию

        lifecycleScope.launch {
            try {
                // Быстрый init: mDNS/DNS до 2.5с, далее fallback на сохранённый IP (если есть)
                val url = ConnectionManager.initBaseUrl(this@SplashActivity, nsdTimeoutMs = 2500)
                Log.i("Splash", "Base URL: $url")
            } catch (t: Throwable) {
                Log.e("Splash", "Init error: ${t.message}")
                Toast.makeText(this@SplashActivity, "Ошибка инициализации сети", Toast.LENGTH_SHORT).show()
            } finally {
                proceedToMain()
            }
        }
    }

    private fun proceedToMain() {
        startActivity(Intent(this, MainActivity::class.java))
        finish()
    }
}
