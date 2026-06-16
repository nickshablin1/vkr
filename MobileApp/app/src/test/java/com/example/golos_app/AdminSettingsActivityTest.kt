package com.example.golos_app

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class AdminSettingsActivityTest {

    private lateinit var context: Context

    @Before
    fun setUp() {
        context = ApplicationProvider.getApplicationContext()
        ApplicationProvider.getApplicationContext<GolosApp>()
    }

    @Test
    fun verifyAndConsume_allowsValidTokenWithinWindow() {
        val token = "token-valid"
        seedAdminGate(token, System.currentTimeMillis() - 1_000)

        assertTrue(AdminGateKeeper.verifyAndConsume(context, token))
    }

    @Test
    fun verifyAndConsume_rejectsMismatchOrExpiredToken() {
        val token = "token-test"
        val staleTimestamp = System.currentTimeMillis() - AdminGateKeeper.VALID_WINDOW_MS - 1

        seedAdminGate(token, System.currentTimeMillis())
        assertFalse(AdminGateKeeper.verifyAndConsume(context, "wrong-token"))

        seedAdminGate(token, staleTimestamp)
        val now = staleTimestamp + AdminGateKeeper.VALID_WINDOW_MS + 1
        assertFalse(AdminGateKeeper.verifyAndConsume(context, token, nowMs = now))
    }

    @Test
    fun isValidIPv4_checksCorrectness() {
        assertTrue(AdminSettingsActivity.isValidIPv4("192.168.1.10"))
        assertTrue(AdminSettingsActivity.isValidIPv4("10.0.0.1"))
        assertFalse(AdminSettingsActivity.isValidIPv4("256.0.0.1"))
        assertFalse(AdminSettingsActivity.isValidIPv4("192.168.1"))
        assertFalse(AdminSettingsActivity.isValidIPv4("192.168.01.1"))
    }

    private fun seedAdminGate(token: String, timestamp: Long) {
        val prefs = context.getSharedPreferences("AdminGate", Context.MODE_PRIVATE)
        prefs.edit()
            .putString("token", token)
            .putLong("ts", timestamp)
            .apply()
    }
}

