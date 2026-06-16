package com.example.golos_app

import com.example.golos_app.util.TimeUtils
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.time.LocalTime

class TimeUtilsTest {

    @Test
    fun parseFlexible_parsesHHmm() {
        val t = TimeUtils.parseFlexible("08:15")
        assertEquals(8, t.hour)
        assertEquals(15, t.minute)
    }

    @Test
    fun parseFlexible_parsesHHmmss() {
        val t = TimeUtils.parseFlexible("08:15:30")
        assertEquals(8, t.hour)
        assertEquals(15, t.minute)
        assertEquals(30, t.second)
    }

    @Test
    fun normalizeToHHmm_trimsSeconds() {
        val s = TimeUtils.normalizeToHHmm("08:15:30")
        assertEquals("08:15", s)
    }

    @Test
    fun normalizeToHHmm_preservesHHmm() {
        val s = TimeUtils.normalizeToHHmm("23:05")
        assertEquals("23:05", s)
    }

    @Test
    fun normalizeToHHmm_nullOrBlank_returnsNull() {
        assertNull(TimeUtils.normalizeToHHmm(null))
        assertNull(TimeUtils.normalizeToHHmm("   "))
    }
}


