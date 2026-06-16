package com.example.golos_app

import android.app.Application
import android.util.Log

class GolosApp : Application() {
    companion object {
        private lateinit var instance: GolosApp
        fun applicationContext() = instance.applicationContext
        private const val TAG = "GolosApp"
    }

    override fun onCreate() {
        super.onCreate()
        instance = this
        // Раньше MulticastLock держали в Application. Теперь он берётся только на время поиска в ConnectionManager.
        // Планировщик фоновой отправки очереди задач (повторы каждые 10 минут через одноразовое пере-планирование)
        try {
            TaskUploadWorker.scheduleEvery10m(this)
        } catch (ise: IllegalStateException) {
            Log.w(TAG, "WorkManager недоступен (вероятно, Robolectric). Пропускаем планирование.", ise)
        }
    }
}
