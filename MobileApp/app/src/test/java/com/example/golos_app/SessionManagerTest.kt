package com.example.golos_app

import android.content.Context
import android.content.SharedPreferences
import androidx.test.core.app.ApplicationProvider
import androidx.work.testing.WorkManagerTestInitHelper
import com.example.golos_app.com.example.golos_app.SessionManager
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class SessionManagerTest {

    private lateinit var context: Context
    private lateinit var prefsApp: SharedPreferences
    private lateinit var prefsUser: SharedPreferences

    @Before
    fun setUp() {
        context = ApplicationProvider.getApplicationContext()
        WorkManagerTestInitHelper.initializeTestWorkManager(context)
        prefsApp = context.getSharedPreferences("AppSettings", Context.MODE_PRIVATE)
        prefsUser = context.getSharedPreferences("UserPrefs", Context.MODE_PRIVATE)
        prefsApp.edit().clear().commit()
        prefsUser.edit().clear().commit()
        ApplicationProvider.getApplicationContext<GolosApp>()
    }

    @Test
    fun saveSession_persistsValuesAndShiftWindow() {
        val manager = SessionManager(context)
        manager.saveSession(
            token = "token-123",
            userId = 10,
            userName = "Test User",
            userLogin = "tester",
            userRole = "supervisor",
            shiftId = 55,
            lineId = 7,
            sectionId = 3
        )
        manager.setShiftWindow("08:00", "20:00")

        assertEquals("token-123", manager.getSessionToken())
        assertEquals(10, manager.getUserId())
        assertEquals(55, manager.getShiftId())
        assertEquals(7, manager.getLineId())
        assertEquals(3, manager.getSectionId())
        assertEquals("08:00", manager.getShiftStart())
        assertEquals("20:00", manager.getShiftEnd())
        assertTrue(manager.isSessionValid())
    }

    @Test
    fun closeSessionAndLogout_clearsPrefsAndInvalidatesSession() {
        val manager = SessionManager(context)
        manager.saveSession(
            token = "token-987",
            userId = 5,
            userName = "User",
            userLogin = "login",
            userRole = "supervisor",
            shiftId = 1,
            lineId = 2,
            sectionId = 3
        )
        manager.setShiftWindow("07:00", "19:00")

        manager.closeSessionAndLogout()

        assertNull(manager.getSessionToken())
        assertEquals(-1, manager.getUserId())
        assertEquals(-1, manager.getShiftId())
        assertEquals(-1, manager.getLineId())
        assertEquals(-1, manager.getSectionId())
        assertNull(manager.getShiftStart())
        assertNull(manager.getShiftEnd())
        assertFalse(manager.isSessionValid())

        assertFalse(prefsApp.contains("session_token"))
        assertFalse(prefsUser.contains("session_token"))
    }
}

