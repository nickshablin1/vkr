package com.example.golos_app.util

import java.time.LocalTime
import java.time.format.DateTimeFormatter
import java.time.format.DateTimeFormatterBuilder

object TimeUtils {
    // Парсер, который понимает и HH:mm, и HH:mm:ss
    private val FLEXIBLE_TIME_FORMATTER: DateTimeFormatter = DateTimeFormatterBuilder()
        .appendPattern("HH:mm")
        .optionalStart().appendPattern(":ss").optionalEnd()
        .toFormatter()

    private val OUT_FORMAT: DateTimeFormatter = DateTimeFormatter.ofPattern("HH:mm")

    /** Парсит и HH:mm, и HH:mm:ss */
    fun parseFlexible(raw: String?): LocalTime {
        require(!raw.isNullOrBlank()) { "Time string is null or blank" }
        return LocalTime.parse(raw.trim(), FLEXIBLE_TIME_FORMATTER)
    }

    /** Приводит любое сырьё к формату HH:mm (для хранения в prefs) */
    fun normalizeToHHmm(raw: String?): String? {
        if (raw.isNullOrBlank()) return null
        val t = parseFlexible(raw)
        return t.format(OUT_FORMAT)
    }
}
