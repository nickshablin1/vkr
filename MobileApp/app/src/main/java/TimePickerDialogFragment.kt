package com.example.golos_app

import android.app.Dialog
import android.os.Bundle
import android.widget.NumberPicker
import android.widget.Spinner
import android.widget.ArrayAdapter
import java.text.SimpleDateFormat
import java.util.Locale
import androidx.appcompat.app.AlertDialog
import androidx.fragment.app.DialogFragment
import java.util.*

class TimePickerDialogFragment(
    private val onDateTimeSelected: (year: Int, month: Int, day: Int, hour: Int, minute: Int) -> Unit
) : DialogFragment() {

    override fun onCreateDialog(savedInstanceState: Bundle?): Dialog {
        val inflater = requireActivity().layoutInflater
        val view = inflater.inflate(R.layout.dialog_close_task, null)

        val dateSpinner = view.findViewById<Spinner>(R.id.dateSpinner)
        val hourPicker = view.findViewById<NumberPicker>(R.id.hourPicker)
        val minutePicker = view.findViewById<NumberPicker>(R.id.minutePicker)

        val calendar = Calendar.getInstance()
        val dateOptions = (0..6).map { offset ->
            (calendar.clone() as Calendar).apply { add(Calendar.DAY_OF_YEAR, -offset) }
        }
        val dayFormatter = SimpleDateFormat("EEEE", Locale.getDefault())
        val dateFormatter = SimpleDateFormat("dd.MM.yyyy", Locale.getDefault())
        val labels = dateOptions.map { cal ->
            val day = dayFormatter.format(cal.time).replaceFirstChar { ch ->
                if (ch.isLowerCase()) ch.titlecase(Locale.getDefault()) else ch.toString()
            }
            "$day (${dateFormatter.format(cal.time)})"
        }
        dateSpinner.adapter = ArrayAdapter(
            requireContext(),
            android.R.layout.simple_spinner_item,
            labels
        ).also { it.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item) }
        dateSpinner.setSelection(0, false)

        hourPicker.minValue = 0
        hourPicker.maxValue = 23
        hourPicker.value = calendar.get(Calendar.HOUR_OF_DAY)

        minutePicker.minValue = 0
        minutePicker.maxValue = 59
        minutePicker.value = calendar.get(Calendar.MINUTE)

        return AlertDialog.Builder(requireContext())
            .setView(view)
            .setTitle("Выберите дату и время закрытия")
            .setPositiveButton("ОК") { _, _ ->
                val selectedCal = dateOptions[dateSpinner.selectedItemPosition]
                onDateTimeSelected(
                    selectedCal.get(Calendar.YEAR),
                    selectedCal.get(Calendar.MONTH),
                    selectedCal.get(Calendar.DAY_OF_MONTH),
                    hourPicker.value,
                    minutePicker.value
                )
            }
            .setNegativeButton("Отмена", null)
            .create()
    }
}
