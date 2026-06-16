package com.example.golos_app

import android.content.Context
import android.graphics.Color
import android.graphics.drawable.Drawable
import androidx.core.content.ContextCompat

object NotificationHelper {

    fun showSuccess(context: Context, task: TaskStatusResponse) {
        showStatusDialog(
            context = context,
            color = ContextCompat.getColor(context, R.color.green_border),
            icon = ContextCompat.getDrawable(context, R.drawable.ic_success)!!,
            message = formatSuccessMessage(task)
        )
    }

    fun showError(
        context: Context,
        title: String,
        message: String
    ) {
        showStatusDialog(
            context = context,
            color = Color.RED,
            icon = ContextCompat.getDrawable(context, R.drawable.ic_error)!!,
            message = "⚠️ $title\n$message"
        )
    }

    fun showServerError(context: Context) {
        showErrorDialog(
            context,
            formatServerErrorMessage(),
            Color.RED,
            ContextCompat.getDrawable(context, R.drawable.ic_error)!!
        )
    }

    fun showTimeout(context: Context) {
        showStatusDialog(
            context,
            Color.parseColor("#FFA500"),
            ContextCompat.getDrawable(context, R.drawable.ic_error)!!,
            "Сервер не отвечает. Проверьте подключение к интернету или попробуйте позже"
        )
    }

    fun showNetworkError(context: Context, e: Exception) {
        showErrorDialog(
            context,
            formatNetworkErrorMessage(e),
            Color.RED,
            ContextCompat.getDrawable(context, R.drawable.ic_error)!!
        )
    }

    private fun formatSuccessMessage(task: TaskStatusResponse): String {
        return """
            ✅ Запись успешно обработана
            Время: ${task.equipmentFailureTime ?: "Н/Д"}
            Информация: ${task.equipmentFailureInfo ?: "Н/Д"}
            Текст записи: ${task.equipmentFailureRawText?.take(50) ?: "Н/Д"}...
        """.trimIndent()
    }

    fun showTimeout(context: Context, message: String = "Сервер не отвечает. Проверьте подключение к интернету или попробуйте позже") {
        showStatusDialog(
            context,
            Color.parseColor("#FFA500"),
            ContextCompat.getDrawable(context, R.drawable.ic_error)!!,
            message
        )
    }

    private fun formatServerErrorMessage(): String {
        return """
            Ошибка на сервере!
            Возможные причины:
            - Проблемы с подключением к серверу
            - Ошибка обработки аудио
            - Некорректные данные задачи
        """.trimIndent()
    }

    private fun formatNetworkErrorMessage(e: Exception): String {
        return when (e) {
            is java.net.ConnectException -> "Не удалось подключиться к серверу"
            is java.net.SocketTimeoutException -> "Таймаут соединения"
            else -> "Сетевая ошибка: ${e.localizedMessage}"
        }
    }

    fun showErrorDialog(
        context: Context,
        message: String,
        color: Int,
        icon: Drawable
    ) {
        if (context is MainWindowActivity) {
            context.showErrorDialog(message, color, icon)
        }
    }

    fun showStatusDialog(
        context: Context,
        color: Int,
        icon: Drawable,
        message: String
    ) {
        if (context is MainWindowActivity) {
            context.showStatusDialog(color, icon, message)
        }
    }
}
