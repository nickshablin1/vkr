package com.example.golos_app.database

import android.util.Log
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.sql.DriverManager

object DatabaseHelper {
    private const val DB_URL = "jdbc:postgresql://HOST:5432/DB_NAME?ssl=false"
    private const val DB_USER = "DB_USER"
    private const val DB_PASSWORD = "DB_PASSWORD"

    suspend fun authenticateUser(login: String, password: String): String {
        return try {
            withContext(Dispatchers.IO) {
                // Удалите Class.forName, так как драйвер регистрируется автоматически
                DriverManager.getConnection(DB_URL, DB_USER, DB_PASSWORD).use { connection ->
                    val query = "SELECT * FROM users WHERE login = ? AND password = crypt(?, password)"
                    connection.prepareStatement(query).use { statement ->
                        statement.setString(1, login)
                        statement.setString(2, password)
                        val result = statement.executeQuery()
                        if (result.next()) "Успех" else "Ошибка"
                    }
                }
            }
        } catch (e: Exception) {
            Log.e("DB", "Ошибка подключения", e)
            "Ошибка сервера"
        }
    }
}
