package com.example.golos_app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ShiftModelTest {

    @Test
    fun shiftResponse_toShift_parsesVariousFormats() {
        // HH:mm:ss
        val r1 = ShiftResponse(
            1,
            "Day",
            "2025-01-01T00:00:00Z",
            "2025-01-01T08:15:00Z",
            "2025-01-01T20:45:00Z",
            true
        )
        val s1 = r1.toShift()
        assertEquals("08:15", s1.startsAt)
        assertEquals("20:45", s1.endsAt)

        // Already HH:mm
        val r2 = ShiftResponse(
            2,
            "Night",
            "2025-01-01T00:00:00Z",
            "22:00",
            "06:00",
            true
        )
        val s2 = r2.toShift()
        assertEquals("22:00", s2.startsAt)
        assertEquals("06:00", s2.endsAt)

        // Raw with seconds
        val r3 = ShiftResponse(
            3,
            "Eve",
            "2025-01-01T00:00:00Z",
            "16:30:59",
            "23:59:59",
            true
        )
        val s3 = r3.toShift()
        assertEquals("16:30", s3.startsAt)
        assertEquals("23:59", s3.endsAt)
    }

    @Test
    fun shiftValidation_checksFields() {
        val ok = Shift(10, "Morning", "08:00", "20:00", true)
        assertTrue(ok.isValid())

        val okResp = ShiftResponse(
            10,
            "Morning",
            "2025-01-01T00:00:00Z",
            "08:00",
            "20:00",
            true
        )
        assertTrue(okResp.isValid())
    }
}


