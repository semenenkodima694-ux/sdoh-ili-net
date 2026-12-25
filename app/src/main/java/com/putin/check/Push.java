package com.putin.check;

import android.app.*;
import android.os.Build;
import com.google.firebase.messaging.*;

// показывает уведомление, когда приложение открыто (в фоне это делает сама система)
public class Push extends FirebaseMessagingService {
    @Override public void onMessageReceived(RemoteMessage m) {
        RemoteMessage.Notification n = m.getNotification();
        if (n == null) return;
        MainActivity.channel(this);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(this, "daily") : new Notification.Builder(this);
        getSystemService(NotificationManager.class).notify(1,
            b.setSmallIcon(R.drawable.bell).setContentTitle(n.getTitle()).setContentText(n.getBody()).setAutoCancel(true).build());
    }
}
