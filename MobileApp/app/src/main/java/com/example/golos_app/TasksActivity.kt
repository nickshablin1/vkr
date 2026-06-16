package com.example.golos_app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.SharedPreferences
import android.os.Build
import android.os.Bundle
import android.util.Log
import android.view.LayoutInflater
import android.view.View
 import android.widget.Button
import android.widget.ImageButton
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.annotation.RequiresApi
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.AsyncListDiffer
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.*
import android.view.ViewGroup
import androidx.fragment.app.DialogFragment



class TasksActivity : AppCompatActivity() {

    private lateinit var recyclerView: RecyclerView
    private lateinit var progressBar: ProgressBar
    private val tasks = Collections.synchronizedList(ArrayList<TaskStatusResponse>())
    private lateinit var sharedPreferences: SharedPreferences
    private lateinit var adapter: TasksAdapter
    private lateinit var differ: AsyncListDiffer<TaskStatusResponse>
    private var pollingJobs = mutableMapOf<String, Job>()

    private val taskUpdateReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            intent?.getStringExtra("task_id")?.let { uuid ->
                startPollingForTask(uuid)
            }
        }
    }

    private val diffCallback = object : DiffUtil.ItemCallback<TaskStatusResponse>() {
        override fun areItemsTheSame(oldItem: TaskStatusResponse, newItem: TaskStatusResponse): Boolean {
            return oldItem.uuid == newItem.uuid
        }

        override fun areContentsTheSame(oldItem: TaskStatusResponse, newItem: TaskStatusResponse): Boolean {
            return oldItem == newItem
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_tasks)
        sharedPreferences = getSharedPreferences("UserPrefs", Context.MODE_PRIVATE)

        initViews()
        loadTasks()
        handleNewTaskIntent()
    }

    private fun initViews() {
        recyclerView = findViewById(R.id.recyclerView)
        progressBar = findViewById(R.id.progressBar)
        val btnBack: ImageButton = findViewById(R.id.btn_back)

        recyclerView.layoutManager = LinearLayoutManager(this)
        adapter = TasksAdapter { uuid ->
            showTimePickerDialog(uuid)
        }

        differ = AsyncListDiffer(adapter, diffCallback)
        recyclerView.adapter = adapter

        btnBack.setOnClickListener { finish() }
    }

    @RequiresApi(Build.VERSION_CODES.TIRAMISU)
    override fun onResume() {
        super.onResume()
        val filter = IntentFilter("TASK_UPDATED")
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            registerReceiver(taskUpdateReceiver, filter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            @Suppress("DEPRECATION")
            registerReceiver(taskUpdateReceiver, filter)
        }
    }


    private fun showTimePickerDialog(uuid: String) {
        val dialog = TimePickerDialogFragment { year, month, day, hour, minute ->
            val calendar = Calendar.getInstance().apply {
                set(Calendar.YEAR, year)
                set(Calendar.MONTH, month)
                set(Calendar.DAY_OF_MONTH, day)
                set(Calendar.HOUR_OF_DAY, hour)
                set(Calendar.MINUTE, minute)
                set(Calendar.SECOND, 0)
                set(Calendar.MILLISECOND, 0)
            }

            val sdf = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS", Locale.getDefault())
            val formattedDate = sdf.format(calendar.time)

            lifecycleScope.launch(Dispatchers.IO) {
                try {
                    val response = RetrofitClient.createService(ApiService::class.java)
                        .closeTask(CloseTaskRequest(uuid, formattedDate))

                    if (response.isSuccessful) {
                        updateLocalData(uuid)
                    } else {
                        handleError(response.code(), response.errorBody()?.string())
                    }
                } catch (e: Exception) {
                    withContext(Dispatchers.Main) {
                        showToast("Ошибка: ${e.localizedMessage}")
                    }
                }
            }
        }
        dialog.show(supportFragmentManager, "timePicker")
    }


    override fun onPause() {
        super.onPause()
        try {
            unregisterReceiver(taskUpdateReceiver)
        } catch (e: IllegalArgumentException) {
            Log.e("TasksActivity", "Receiver not registered", e)
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        pollingJobs.values.forEach { it.cancel() }
        pollingJobs.clear()
    }

    private fun handleNewTaskIntent() {
        intent.getStringExtra("new_task_uuid")?.let { uuid ->
            startPollingForTask(uuid)
        }
    }

    private fun startPollingForTask(uuid: String) {
        pollingJobs[uuid] = CoroutineScope(Dispatchers.IO).launch {
            val startTime = System.currentTimeMillis()
            var isFinished = false

            while (isActive && !isFinished) {
                try {
                    if (System.currentTimeMillis() - startTime > 60000) {
                        withContext(Dispatchers.Main) {
                            NotificationHelper.showTimeout(
                                this@TasksActivity,
                                "Задача $uuid обрабатывается дольше обычного"
                            )
                        }
                        isFinished = true
                        return@launch
                    }

                    val response = RetrofitClient.createService(ApiService::class.java)
                        .getTaskByUuid(uuid)

                    when (response.body()?.status) {
                        "PARSED" -> {
                            withContext(Dispatchers.Main) {
                                NotificationHelper.showSuccess(
                                    this@TasksActivity,
                                    response.body()!!
                                )
                            }
                            isFinished = true
                        }
                        "ERROR" -> {
                            withContext(Dispatchers.Main) {
                                NotificationHelper.showError(
                                    this@TasksActivity,
                                    "Ошибка задачи",
                                    "Сервер вернул статус ERROR"
                                )
                            }
                            isFinished = true
                        }
                        else -> delay(5000)
                    }
                } catch (e: Exception) {
                    withContext(Dispatchers.Main) {
                        NotificationHelper.showNetworkError(this@TasksActivity, e)
                    }
                    isFinished = true
                }
            }
        }
    }



    private fun handleProcessedTask(task: TaskStatusResponse) {
        val missingFields = listOf(
            task.equipmentFailureTime,
            task.equipmentFailureInfo,
            task.equipmentFailureReason,
            task.equipmentFailureRawText,
            task.equipmentFailureCorrectedText
        ).filter { it.isNullOrEmpty() }

        if (missingFields.isEmpty()) {
            NotificationHelper.showSuccess(this, task)
        } else {
            NotificationHelper.showError(
                this,
                "Ошибка в задаче ${task.uuid}",
                "Не заполнено ${missingFields.size} полей"
            )
        }
    }

    private fun updateTaskInList(task: TaskStatusResponse) {
        synchronized(tasks) {
            val index = tasks.indexOfFirst { it.uuid == task.uuid }
            if (index != -1) {
                tasks[index] = task
            } else {
                tasks.add(task)
            }
        }
        differ.submitList(tasks.toList())
    }

	private fun loadTasks() {
		progressBar.visibility = View.VISIBLE
		lifecycleScope.launch(Dispatchers.IO) {
			fetchAndDisplayFilteredTasks(fallbackToSaved = true)
		}
	}

	private suspend fun fetchAndDisplayFilteredTasks(fallbackToSaved: Boolean) {
		try {
			val lineId = sharedPreferences.getInt("lineId", -1).takeIf { it != -1 }
				?: RetrofitClient.getSelectedLineId()

			if (lineId == -1) {
				withContext(Dispatchers.Main) {
					progressBar.visibility = View.GONE
					showToast("Не выбранa линия")
				}
				return
			}

			val response = RetrofitClient.createService(ApiService::class.java)
				.getFilteredTasks(lineId = lineId)

			if (response.isSuccessful) {
				val list = response.body().orEmpty()
				synchronized(tasks) {
					tasks.clear()
					tasks.addAll(list)
				}
				withContext(Dispatchers.Main) {
					differ.submitList(tasks.toList())
					progressBar.visibility = View.GONE
				}
			} else if (fallbackToSaved) {
				loadSavedTasksFallback()
			} else {
				withContext(Dispatchers.Main) {
					progressBar.visibility = View.GONE
				}
			}
		} catch (_: Exception) {
			if (fallbackToSaved) {
				loadSavedTasksFallback()
			} else {
				withContext(Dispatchers.Main) {
					progressBar.visibility = View.GONE
				}
			}
		}
	}

	private suspend fun loadSavedTasksFallback() {
		synchronized(tasks) { tasks.clear() }
		val uuids = sharedPreferences.getStringSet("saved_tasks", emptySet()) ?: emptySet()
		uuids.forEach { uuid ->
			loadSingleTask(uuid)
		}
		withContext(Dispatchers.Main) {
			progressBar.visibility = View.GONE
			if (tasks.isEmpty()) showToast("Нет сохраненных задач")
		}
	}

    private suspend fun loadSingleTask(uuid: String) {
        try {
            val response = RetrofitClient.createService(ApiService::class.java).getTaskByUuid(uuid)
            if (response.isSuccessful) {
                response.body()?.let { task ->
                    withContext(Dispatchers.Main) {
                        updateTaskInList(task)
                        if (task.status == "PARSED") handleProcessedTask(task)
                    }
                }
            }
        } catch (e: Exception) {
            withContext(Dispatchers.Main) {
                NotificationHelper.showNetworkError(this@TasksActivity, e)
            }
        }
    }

    private fun closeTask(uuid: String) {
        lifecycleScope.launch(Dispatchers.IO) {
            try {
                val sdf = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS", Locale.getDefault())
                val response = RetrofitClient.createService(ApiService::class.java)
                    .closeTask(CloseTaskRequest(uuid, sdf.format(Date())))

                if (response.isSuccessful) {
                    updateLocalData(uuid)
                } else {
                    handleError(response.code(), response.errorBody()?.string())
                }
            } catch (e: Exception) {
                withContext(Dispatchers.Main) {
                    showToast("Ошибка: ${e.localizedMessage}")
                }
            }
        }
    }

    private fun updateLocalData(uuid: String) {
        synchronized(tasks) {
            tasks.removeAll { it.uuid == uuid }
        }
        val savedTasks = sharedPreferences.getStringSet("saved_tasks", mutableSetOf())?.toMutableSet()
        savedTasks?.remove(uuid)
        sharedPreferences.edit().putStringSet("saved_tasks", savedTasks).apply()

        lifecycleScope.launch(Dispatchers.Main) {
            differ.submitList(tasks.toList())
            showToast("Задача успешно закрыта")
        }
    }

    private fun handleError(code: Int, errorBody: String?) {
        val errorMessage = when (code) {
            400 -> "Неверный формат UUID"
            404 -> "Задача не найдена"
            500 -> "Внутренняя ошибка сервера"
            else -> "Неизвестная ошибка ($code)"
        }
        showToast("$errorMessage: ${parseErrorDetails(errorBody)}")
    }

    private fun parseErrorDetails(errorBody: String?): String {
        return try {
            JSONObject(errorBody ?: "").getJSONArray("detail")
                .getJSONObject(0)
                .getString("msg")
        } catch (e: Exception) {
            "Не удалось получить детали ошибки"
        }
    }

    private fun showToast(message: String) {
        Toast.makeText(this, message, Toast.LENGTH_SHORT).show()
    }

    inner class TasksAdapter(
        private val onTaskClose: (String) -> Unit
    ) : RecyclerView.Adapter<TasksAdapter.TaskViewHolder>() {

        override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): TaskViewHolder {
            val view = LayoutInflater.from(parent.context)
                .inflate(R.layout.item_task, parent, false)
            return TaskViewHolder(view)
        }

        override fun onBindViewHolder(holder: TaskViewHolder, position: Int) {
            holder.bind(differ.currentList[position])
        }

        override fun getItemCount() = differ.currentList.size

        inner class TaskViewHolder(itemView: View) : RecyclerView.ViewHolder(itemView) {
            private val taskName: TextView = itemView.findViewById(R.id.taskName)
            private val taskTime: TextView = itemView.findViewById(R.id.taskTime)
            private val closeButton: Button = itemView.findViewById(R.id.closeButton)

            fun bind(task: TaskStatusResponse) {
                taskName.text = task.equipmentFailureInfo ?: "Неизвестная задача"
                taskTime.text = "Время: ${task.equipmentFailureTime ?: "Н/Д"}"
                closeButton.setOnClickListener { onTaskClose(task.uuid) }
            }
        }
    }
}
