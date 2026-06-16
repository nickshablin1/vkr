package com.example.golos_app

import android.content.Context
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import java.util.concurrent.TimeUnit

class TaskUploadWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val context = applicationContext
        val items = TaskUploadQueue.listItems(context)
        if (items.isEmpty()) return@withContext Result.success()

        var hadTransientFailures = false

        // Отправляем партиями по 5, параллельно внутри партии
        val batches = items.chunked(5)
        for ((index, batch) in batches.withIndex()) {
            coroutineScope {
                val jobs = batch.map { dir ->
                    async(Dispatchers.IO) {
                        val (ok, _) = TaskUploadQueue.trySendNow(context, dir)
                        val stillExists = dir.exists()
                        if (!ok && stillExists) {
                            hadTransientFailures = true
                        }
                    }
                }
                jobs.awaitAll()
            }
            if (index < batches.lastIndex) {
                delay(10_000) // 10 секунд между партиями
            }
        }

        // Перепланируем одноразовую задачу с задержкой 10 минут,
        // чтобы добиться интервала < 15 минут (ограничение PeriodicWorkRequest).
        scheduleEvery10m(context)
        if (hadTransientFailures) Result.retry() else Result.success()
    }

    companion object {
        private const val UNIQUE_NAME = "task_upload_queue_periodic"

        fun schedulePeriodic(context: Context) {
            val constraints = Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()

            val req = PeriodicWorkRequestBuilder<TaskUploadWorker>(15, TimeUnit.MINUTES)
                .setConstraints(constraints)
                .build()

            WorkManager.getInstance(context).enqueueUniquePeriodicWork(
                UNIQUE_NAME,
                ExistingPeriodicWorkPolicy.UPDATE,
                req
            )
        }

        private const val UNIQUE_NAME_10M = "task_upload_queue_every_10m"
        fun scheduleEvery10m(context: Context) {
            val constraints = Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()

            val req = OneTimeWorkRequestBuilder<TaskUploadWorker>()
                .setInitialDelay(10, TimeUnit.MINUTES)
                .setConstraints(constraints)
                .build()

            WorkManager.getInstance(context).enqueueUniqueWork(
                UNIQUE_NAME_10M,
                ExistingWorkPolicy.REPLACE,
                req
            )
        }
    }
}


