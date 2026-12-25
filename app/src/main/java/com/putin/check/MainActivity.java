package com.putin.check;

import android.app.*;
import android.content.*;
import android.os.*;
import android.widget.*;
import com.google.firebase.messaging.FirebaseMessaging;
import org.json.JSONObject;
import java.io.*;
import java.net.*;

public class MainActivity extends Activity {
    static final String URL_STATUS = "https://raw.githubusercontent.com/semenenkodima694-ux/sdoh-ili-net/main/status.json";
    SharedPreferences prefs;

    static void channel(Context c) {
        if (Build.VERSION.SDK_INT >= 26) c.getSystemService(NotificationManager.class).createNotificationChannel(
            new NotificationChannel("daily", "Ежедневная проверка", NotificationManager.IMPORTANCE_HIGH));
    }

    static void topic(String name, boolean on) {
        if (on) FirebaseMessaging.getInstance().subscribeToTopic(name);
        else FirebaseMessaging.getInstance().unsubscribeFromTopic(name);
    }

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        setContentView(R.layout.main);
        channel(this);
        prefs = getSharedPreferences("p", 0);
        Switch daily = findViewById(R.id.daily);
        daily.setChecked(prefs.getBoolean("daily", true));
        topic("daily", daily.isChecked());
        daily.setOnCheckedChangeListener((v, on) -> { prefs.edit().putBoolean("daily", on).apply(); topic("daily", on); });
        // долгое нажатие на шапку: тестовые уведомления и ошибки (для хозяина)
        findViewById(R.id.header).setOnLongClickListener(v -> {
            boolean on = !prefs.getBoolean("test", false);
            prefs.edit().putBoolean("test", on).apply();
            topic("test", on);
            Toast.makeText(this, on ? "Тестовый режим включён" : "Тестовый режим выключен", Toast.LENGTH_LONG).show();
            return true;
        });
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 1);
    }

    @Override protected void onResume() {
        super.onResume();
        show(prefs.getString("json", null), false);
        new Thread(() -> {
            String json = null;
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(URL_STATUS).openConnection();
                c.setConnectTimeout(10000);
                c.setReadTimeout(10000);
                c.setUseCaches(false);
                try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream(), "UTF-8"))) {
                    json = r.readLine();
                }
            } catch (IOException ignored) { }
            final String got = json;
            runOnUiThread(() -> show(got != null ? got : prefs.getString("json", null), got == null));
        }).start();
    }

    void show(String json, boolean offline) {
        TextView status = findViewById(R.id.status), date = findViewById(R.id.date);
        String text = "…", when = offline ? "Нет связи" : "Загрузка";
        int color = R.color.wait;
        try {
            JSONObject o = new JSONObject(json);
            if (!o.isNull("checked_at")) {
                boolean dead = o.getBoolean("dead");
                String t = o.getString("checked_at");
                text = dead ? "Сдох" : "Не сдох";
                color = dead ? R.color.dead : R.color.alive;
                when = "Проверено " + t.substring(8, 10) + "." + t.substring(5, 7) + "." + t.substring(0, 4)
                     + " в " + t.substring(11, 16) + " (Киев)" + (offline ? "\nНет связи, это старые данные" : "");
                prefs.edit().putString("json", json).apply();
            } else when = "Проверок ещё не было";
        } catch (Exception ignored) { }
        status.setText(text);
        date.setText(when);
        findViewById(R.id.card).getBackground().mutate().setTint(getColor(color));
    }
}
