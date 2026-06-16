package com.example.golos_app

/**
 * Старый NsdHelper удален в пользу ConnectionManager.discoverStrictWithNsd().
 * Этот файл оставлен, чтобы не ломать импорты, но не используется.
 *
 * Если где-то в коде был NsdHelper, переведи логику на ConnectionManager.initBaseUrl(context).
 */
@Deprecated("Use ConnectionManager.initBaseUrl(context)")
class NsdHelper
