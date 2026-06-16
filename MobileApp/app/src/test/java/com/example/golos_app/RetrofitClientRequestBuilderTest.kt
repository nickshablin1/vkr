package com.example.golos_app

import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.LocalDate

class RetrofitClientRequestBuilderTest {

    @Test
    fun makeReleaseRequest_usesOverridesAndTodayDate() {
        val req = RetrofitClient.makeReleaseRequest(
            skuId = 123,
            quantity = 42.5f,
            type = "GOOD",
            createdAtISO = "2025-01-01T12:34:56.789Z",
            lineIdOverride = 9,
            supervisorIdOverride = 77,
            shiftIdOverride = 5
        )

        assertEquals(123, req.skuId)
        assertEquals(9, req.lineId)
        assertEquals(77, req.supervisorId)
        assertEquals(42.5f, req.quantity)
        assertEquals("GOOD", req.type)
        assertEquals(5, req.shift)
        assertEquals("2025-01-01T12:34:56.789Z", req.createdAt)
        assertEquals(LocalDate.now().toString(), req.releaseDate)
    }
}


