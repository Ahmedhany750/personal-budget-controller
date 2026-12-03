package org.pbc.personalbudgetcontroller;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.net.Uri;
import android.os.Build;
import android.provider.Telephony;
import java.io.File;
import java.math.BigDecimal;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Imports new provider rows after the protected Android SMS-arrival broadcast. */
public final class PaymentSmsReceiver extends BroadcastReceiver {
    private static final String CHANNEL = "payment_imports";
    private static final long LOOKBACK_MS = 120_000L;
    private static final Pattern SENSITIVE = Pattern.compile(
        "\\b(?:otp|pin|passcode|password|verification code|security code|do not share|failed|declined|pending|reversed)\\b"
        + "|رمز|كود|كلمة المرور|الرقم السري|فشل|مرفوض", Pattern.CASE_INSENSITIVE);
    private static final Pattern IN = Pattern.compile(
        "\\b(?:received|credited)\\b|استلمت|تم إضافة|تم اضافة", Pattern.CASE_INSENSITIVE);
    private static final Pattern OUT = Pattern.compile(
        "\\b(?:sent|debited|paid|spent|purchase|withdrawn)\\b|تم خصم|تم تحويل|دفعت", Pattern.CASE_INSENSITIVE);
    private static final String NUMBER = "[0-9٠-٩۰-۹]+(?:[,٬][0-9٠-٩۰-۹]{3})*(?:[.٫][0-9٠-٩۰-۹]{1,2})?";
    private static final String CURRENCY = "(?:\\bEGP\\b|جنيه)";
    private static final Pattern AMOUNT = Pattern.compile(
        CURRENCY + "\\s*(" + NUMBER + ")|(" + NUMBER + ")\\s*" + CURRENCY, Pattern.CASE_INSENSITIVE);

    @Override
    public void onReceive(Context context, Intent intent) {
        if (!Telephony.Sms.Intents.SMS_RECEIVED_ACTION.equals(intent.getAction()) || !eligible(context)) {
            return;
        }
        PendingResult pending = goAsync();
        Context app = context.getApplicationContext();
        new Thread(() -> {
            try {
                int imported = scan(app);
                if (imported == 0 && eligible(app)) {
                    // The messaging app can commit the inbox row after dispatching the broadcast.
                    Thread.sleep(700);
                    imported = scan(app);
                }
                if (imported > 0 && eligible(app)) {
                    notifyImported(app);
                }
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
            } catch (RuntimeException ignored) {
                // Keep raw financial messages out of diagnostic logs.
            } finally {
                pending.finish();
            }
        }, "payment-sms-import").start();
    }

    private static boolean eligible(Context context) {
        return new File(context.getFilesDir(), "sms-enabled").isFile()
            && context.checkSelfPermission(Manifest.permission.READ_SMS) == PackageManager.PERMISSION_GRANTED;
    }

    private static int scan(Context context) {
        File path = new File(context.getFilesDir(), "ledger.sqlite3");
        if (!path.isFile() || !eligible(context)) {
            return 0;
        }
        String since = Long.toString(System.currentTimeMillis() - LOOKBACK_MS);
        try (Cursor rows = context.getContentResolver().query(Uri.parse("content://sms/inbox"),
                new String[] {"_id", "address", "date", "body"}, "date >= ?",
                new String[] {since}, "date ASC")) {
            if (rows == null) {
                return 0;
            }
            int imported = 0;
            try (SQLiteDatabase db = SQLiteDatabase.openDatabase(path.getPath(), null, SQLiteDatabase.OPEN_READWRITE)) {
                while (rows.moveToNext() && eligible(context)) {
                    String sender = rows.getString(1);
                    String service = serviceName(sender);
                    long amount = parseAmount(rows.getString(3));
                    if (service != null && amount != 0 && store(db, rows.getLong(0), rows.getLong(2), sender, service, amount)) {
                        imported++;
                    }
                }
            }
            return imported;
        }
    }

    static String serviceName(String sender) {
        if (sender == null) {
            return null;
        }
        switch (sender.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]", "")) {
            case "instapay": return "InstaPay";
            case "vodafonecash": return "Vodafone Cash";
            case "cib": return "CIB";
            case "nbe": return "National Bank of Egypt";
            case "banquemisr": return "Banque Misr";
            case "qnb":
            case "qnbalahli": return "QNB";
            default: return null;
        }
    }

    static long parseAmount(String message) {
        if (message == null || SENSITIVE.matcher(message).find()) {
            return 0;
        }
        boolean incoming = IN.matcher(message).find();
        boolean outgoing = OUT.matcher(message).find();
        Matcher matcher = AMOUNT.matcher(message);
        if (incoming == outgoing || !matcher.find()) {
            return 0;
        }
        String raw = matcher.group(1) != null ? matcher.group(1) : matcher.group(2);
        if (matcher.find()) {
            return 0;
        }
        StringBuilder digits = new StringBuilder();
        for (char c : raw.toCharArray()) {
            if (c == '.' || c == '٫') {
                digits.append('.');
            } else if (c != ',' && c != '٬') {
                digits.append(Character.digit(c, 10));
            }
        }
        try {
            long cents = new BigDecimal(digits.toString()).movePointRight(2).longValueExact();
            return cents <= 99_999_999_900L ? (incoming ? cents : -cents) : 0;
        } catch (NumberFormatException | ArithmeticException ignored) {
            return 0;
        }
    }

    private static boolean store(SQLiteDatabase db, long id, long received, String sender, String service, long amount) {
        db.beginTransaction();
        try (Cursor existing = db.rawQuery("SELECT 1 FROM sms_imports WHERE sms_id=? AND received_ms=?",
                new String[] {Long.toString(id), Long.toString(received)})) {
            if (existing.moveToFirst()) {
                return false;
            }
            ContentValues entry = new ContentValues();
            entry.put("date", new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date(received)));
            entry.put("note", service);
            entry.put("category", "Other");
            entry.put("amount", amount);
            long transaction = db.insertOrThrow("transactions", null, entry);
            ContentValues metadata = new ContentValues();
            metadata.put("sms_id", id);
            metadata.put("received_ms", received);
            metadata.put("sender", sender);
            metadata.put("service", service);
            metadata.put("transaction_id", transaction);
            db.insertOrThrow("sms_imports", null, metadata);
            db.setTransactionSuccessful();
            return true;
        } finally {
            db.endTransaction();
        }
    }

    public static void notifyImported(Context context) {
        if (Build.VERSION.SDK_INT >= 33
                && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            return;
        }
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        String language = Locale.getDefault().getLanguage();
        File prefs = new File(context.getFilesDir(), "preferences.json");
        if (prefs.isFile()) {
            try (java.io.FileInputStream file = new java.io.FileInputStream(prefs)) {
                byte[] buffer = new byte[4096];
                int length = file.read(buffer);
                if (length > 0) {
                    language = new org.json.JSONObject(new String(buffer, 0, length,
                        java.nio.charset.StandardCharsets.UTF_8)).optString("language", language);
                }
            } catch (java.io.IOException | org.json.JSONException ignored) {
                // Use the system language if app preferences are unavailable.
            }
        }
        String title = "Ledger updated";
        String message = "Payment activity was imported.";
        if (language.startsWith("ar")) {
            title = "السجل اتحدّث";
            message = "تم استيراد معاملات دفع.";
        } else if (language.equals("fr")) {
            title = "Registre mis à jour";
            message = "Des paiements ont été importés.";
        }
        Notification.Builder builder;
        if (Build.VERSION.SDK_INT >= 26) {
            manager.createNotificationChannel(new NotificationChannel(CHANNEL, title, NotificationManager.IMPORTANCE_DEFAULT));
            builder = new Notification.Builder(context, CHANNEL);
        } else {
            builder = new Notification.Builder(context).setPriority(Notification.PRIORITY_DEFAULT);
        }
        Intent launch = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
        if (launch != null) {
            builder.setContentIntent(PendingIntent.getActivity(context, 0, launch,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
        }
        manager.notify(301, builder.setSmallIcon(android.R.drawable.stat_notify_more)
            .setContentTitle(title).setContentText(message).setAutoCancel(true)
            .setVisibility(Notification.VISIBILITY_PRIVATE).build());
    }
}
