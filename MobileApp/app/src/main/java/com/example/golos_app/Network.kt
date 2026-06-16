package com.example.golos_app

import android.content.Context
import android.util.Log
import kotlinx.parcelize.Parcelize
import android.os.Parcelable
import okhttp3.*
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Response
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.*
import java.util.concurrent.TimeUnit
import com.google.gson.annotations.SerializedName
import com.google.gson.GsonBuilder
import java.text.SimpleDateFormat
import java.util.*
import org.json.JSONObject

// ===== Запросы / Ответы =====

data class SessionUpdateRequest(
    @SerializedName("sessions")
    val sessions: List<SessionUpdateItem>
)

data class SessionUpdateItem(
    @SerializedName("token") val token: String? = null,
    @SerializedName("user_id") val userId: Int? = null,
    @SerializedName("line_id") val lineId: Int? = null,
    @SerializedName("shift_id") val shiftId: Int? = null,
    @SerializedName("created_at") val createdAt: String? = null,
    @SerializedName("is_active") val isActive: Boolean? = null
)

data class ShiftResponse(
    @SerializedName("id") val id: Int,
    @SerializedName("name") val name: String,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("starts_at") val startsAt: String,
    @SerializedName("ends_at") val endsAt: String,
    @SerializedName("is_active") val isActive: Boolean
) {
    fun isValid(): Boolean = id > 0 && name != "string" && isActive

    fun toShift(): Shift {
        val startTime = parseTimeFromDateTime(this.startsAt)
        val endTime = parseTimeFromDateTime(this.endsAt)
        return Shift(
            id = this.id,
            name = this.name,
            startsAt = startTime,
            endsAt = endTime,
            isActive = this.isActive
        )
    }

    private fun parseTimeFromDateTime(dateTime: String): String {
        return try {
            val s = dateTime.trim()
            when {
                // ISO-8601 с датой: берём часть после 'T', до '.' или 'Z'
                s.contains("T") && s.contains(":") -> {
                    val timePart = s.substringAfter("T").substringBefore("Z").substringBefore(".")
                    if (timePart.length >= 5) timePart.substring(0, 5) else timePart
                }
                // Чистое время: HH:mm:ss или HH:mm
                s.contains(":") -> if (s.length >= 5) s.substring(0, 5) else s
                else -> s
            }
        } catch (_: Exception) {
            dateTime
        }
    }
}

data class Shift(
    val id: Int,
    val name: String,
    val startsAt: String, // HH:mm
    val endsAt: String,   // HH:mm
    val isActive: Boolean
) {
    override fun toString(): String = "$startsAt - $endsAt"
    fun isValid(): Boolean = id > 0 && name.isNotBlank() && isActive
}

data class User(
    @SerializedName("id") val id: Int,
    @SerializedName("full_name") val fullName: String,
    @SerializedName("login") val login: String,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("updated_at") val updatedAt: String,
    @SerializedName("is_active") val isActive: Boolean,
    @SerializedName("role") val role: String
)

data class SessionResponse(
    @SerializedName("id") val id: Int,
    @SerializedName("user_id") val userId: Int,
    @SerializedName("line_id") val lineId: Int,
    @SerializedName("shift_id") val shiftId: Int,
    @SerializedName("token") val token: String,
    @SerializedName("is_active") val isActive: Boolean,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("user") val user: User? = null
)

data class CreateSessionsRequest(
    @SerializedName("sessions") val sessions: List<CreateSessionItem>
)

data class CreateSessionItem(
    @SerializedName("user_id") val userId: Int,
    @SerializedName("line_id") val lineId: Int,
    @SerializedName("shift_id") val shiftId: Int,
    @SerializedName("is_active") val isActive: Boolean? = true
)

data class LoginRequest(
    val lineId: Int,
    val sectionId: Int
)

data class LoginResponse(
    val success: Boolean,
    val token: String?,
    val supervisor_id: Int,
    val line_id: Int,
    val message: String? = null
)

data class LineResponse(
    @SerializedName("id") val id: Int,
    @SerializedName("line_name") val lineName: String
)

data class SectionResponse(
    @SerializedName("id") val id: Int,
    @SerializedName("line_id") val lineId: Int,
    @SerializedName("section_name") val sectionName: String,
    @SerializedName("is_active") val isActive: Boolean
)

data class SkuResponse(
    @SerializedName("id") val id: Int,
    @SerializedName("name") val name: String,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("is_active") val isActive: Boolean,
    @SerializedName("line_id") val lineId: Int,
    @SerializedName("section_id") val sectionId: Int
)

@Parcelize
data class TaskStatusResponse(
    @SerializedName("id") val id: Int,
    @SerializedName("UUID") val uuid: String,
    @SerializedName("task_creation_datetime") val taskCreationDatetime: String,
    @SerializedName("task_close_datetime") val taskCloseDatetime: String?,
    @SerializedName("equipment_failure_time") val equipmentFailureTime: String?,
    @SerializedName("equipment_failure_info") val equipmentFailureInfo: String?,
    @SerializedName("equipment_failure_reason") val equipmentFailureReason: String?,
    @SerializedName("equipment_failure_raw_text") val equipmentFailureRawText: String?,
    @SerializedName("equipment_failure_corrected_text") val equipmentFailureCorrectedText: String?,
    @SerializedName("audio_name") val audioName: String?,
    @SerializedName("supervisor_id") val supervisorId: Int,
    @SerializedName("line_id") val lineId: Int,
    @SerializedName("status") val status: String
) : Parcelable

data class TaskResponse(
    @SerializedName("task_id") val task_id: String,
    val status: String
)

data class ReleaseProductRequest(
    @SerializedName("sku_id") val skuId: Int,
    @SerializedName("line_id") val lineId: Int,
    @SerializedName("supervisor_id") val supervisorId: Int,
    @SerializedName("quantity") val quantity: Float,
    @SerializedName("type") val type: String,
    @SerializedName("shift") val shift: Int,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("release_date") val releaseDate: String
)

data class CloseTaskRequest(
    val UUID: String,
    val task_close_datetime: String,
    val status: String = "DONE"
)

// ===== API =====

interface ApiService {
    @POST("/v1/users/login")
    suspend fun login(@Body request: LoginRequest): Response<LoginResponse>

    @GET("/v1/lines/all_mobile")
    suspend fun getAllLines(): Response<List<LineResponse>>

    @GET("/v1/lines/sections")
    suspend fun getAllSections(
        @Query("line_id") lineId: Int?,
        @Query("is_active") isActive: Boolean? = true
    ): Response<List<SectionResponse>>

    @GET("/v1/products/sku")
    suspend fun getAllSkus(
        @Query("is_active") isActive: Boolean? = true,
        @Query("line_id") lineId: Int? = null,
        @Query("section_id") sectionId: Int? = null
    ): Response<List<SkuResponse>>

    @Multipart
    @POST("/v1/tasks/create")
    suspend fun createTask(
        @Part("task_creation_datetime") taskCreationDatetime: RequestBody,
        @Part("supervisor_id") supervisorId: RequestBody,
        @Part("line_id") lineId: RequestBody,
        @Part("sku_id") skuId: RequestBody,
        @Part audioFile: MultipartBody.Part
    ): Response<TaskResponse>

    @Multipart
    @POST("/v1/tasks/create")
    suspend fun createTaskPriority(
        @Part("task_creation_datetime") taskCreationDatetime: RequestBody,
        @Part("supervisor_id") supervisorId: RequestBody,
        @Part("line_id") lineId: RequestBody,
        @Part("sku_id") skuId: RequestBody,
        @Part("priority") priority: RequestBody,
        @Part audioFile: MultipartBody.Part
    ): Response<TaskResponse>

    @GET("/v1/tasks")
    suspend fun getTaskByUuid(
        @Query("UUID") uuid: String
    ): Response<TaskStatusResponse>
	
	@GET("/v1/tasks/filtered")
	suspend fun getFilteredTasks(
		@Query("status") status: String = "PARSED",
		@Query("status_operator") statusOperator: String = "eq",
		@Query("line_id") lineId: Int,
		@Query("line_operator") lineOperator: String = "eq",
		@Query("source") source: String = "MOBILE",
		@Query("source_operator") sourceOperator: String = "eq"
	): Response<List<TaskStatusResponse>>

    @PATCH("/v1/tasks/close")
    suspend fun closeTask(@Body request: CloseTaskRequest): Response<Void>

    @POST("/v1/products/release")
    suspend fun releaseProduct(@Body request: ReleaseProductRequest): Response<Map<String, Any>>

    @POST("/v1/users/sessions")
    @retrofit2.http.Headers("Content-Type: application/json")
    suspend fun createSessions(
        @Body request: CreateSessionsRequest
    ): Response<List<SessionResponse>>

    @GET("/v1/users/sessions")
    suspend fun getSessions(
        @Query("is_active") isActive: Boolean? = null,
        @Query("line_id") lineId: Int
    ): Response<List<SessionResponse>>

    @GET("/v1/users")
    suspend fun getUsers(): Response<List<User>>

    @PATCH("/v1/users/sessions")
    suspend fun updateSessions(@Body updateRequest: SessionUpdateRequest): Response<List<SessionResponse>>

    @GET("/v1/lines/sections")
    suspend fun getSectionsByLine(
        @Query("line_id") lineId: Int,
        @Query("is_active") isActive: Boolean = true
    ): Response<List<SectionResponse>>

    @GET("/v1/users/shifts")
    suspend fun getShifts(
        @Query("is_active") isActive: Boolean? = null
    ): Response<List<ShiftResponse>>

    @GET("/v1/lines/all")
    suspend fun getActiveLines(
        @Query("is_active") isActive: Boolean = true
    ): Response<List<LineResponse>>

    @GET("/v1/users")
    suspend fun getSupervisors(): Response<List<User>>

    @GET("/v1/products/sku")
    suspend fun getActiveSkus(
        @Query("is_active") isActive: Boolean = true
    ): Response<List<SkuResponse>>
}

// ===== Retrofit =====

object RetrofitClient {
    // Больше не держим дефолтный baseUrl и кандидатов — адрес берём только из сохранённого IP

    private val session by lazy {
        com.example.golos_app.com.example.golos_app.SessionManager(GolosApp.applicationContext())
    }

    private val gson = GsonBuilder()
        .setDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'")
        .create()

    // Базовый OkHttpClient: логи, персист успешного primary, токен
    private val okHttpClient: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .addInterceptor(HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BODY })
            .addInterceptor { chain ->                                   // заголовки и токен
                val original = chain.request()
                val token = session.getSessionToken()
                val builder = original.newBuilder()
                    .addHeader("Accept", "application/json")
                if (!token.isNullOrEmpty()) {
                    builder.addHeader("Authorization", "Bearer $token")
                }
                val req = builder.build()
                Log.d("Network", "Request: ${req.url}")
                chain.proceed(req)
            }
            .connectTimeout(40, TimeUnit.SECONDS)
            .readTimeout(40, TimeUnit.SECONDS)
            .writeTimeout(40, TimeUnit.SECONDS)
            .build()
    }

    private fun retrofit(): Retrofit {
        // Фабрика вызовов: всегда пытается использовать сохранённый IP; при ошибке — mDNS-поиск и ретрай
        val callFactory = FailoverCallFactory(okHttpClient, {
            val (h, p) = ConnectionManager.getSavedHostAndPort(GolosApp.applicationContext())
            if (!h.isNullOrBlank() && p != null) h to p else null
        })
        return Retrofit.Builder()
            // Плейсхолдер: реальные host/port подставляются фабрикой вызовов
            .baseUrl("http://0.0.0.0/")
            .addConverterFactory(GsonConverterFactory.create(gson))
            .callFactory(callFactory)
            .build()
    }

    fun <T> createService(serviceClass: Class<T>): T = retrofit().create(serviceClass)

    fun getSelectedLineId(): Int = session.getLineId()
    fun getSectionId(): Int = session.getSectionId()

    fun todayDate(): String = java.time.LocalDate.now().toString()

    fun makeReleaseRequest(
        skuId: Int,
        quantity: Float,
        type: String,
        createdAtISO: String,
        lineIdOverride: Int? = null,
        supervisorIdOverride: Int? = null,
        shiftIdOverride: Int? = null
    ): ReleaseProductRequest {
        val line = lineIdOverride ?: session.getLineId()
        val supervisor = supervisorIdOverride ?: session.getUserId()
        val shiftId = shiftIdOverride ?: session.getShiftId()
        return ReleaseProductRequest(
            skuId = skuId,
            lineId = line,
            supervisorId = supervisor,
            quantity = quantity,
            type = type,
            shift = shiftId,
            createdAt = createdAtISO,
            releaseDate = todayDate()
        )
    }
}
