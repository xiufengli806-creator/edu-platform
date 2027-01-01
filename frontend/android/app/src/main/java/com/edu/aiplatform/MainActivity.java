package com.edu.aiplatform;

import android.Manifest.permission;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;

import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;

import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    private static final int REQ_RECORD_AUDIO = 1001;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        requestMicPermission();
    }

    /**
     * 主动请求麦克风权限，确保 WebView 内 getUserMedia 能正常使用。
     * 若用户已授权/已拒绝则不再弹窗。
     */
    private void requestMicPermission() {
        if (ContextCompat.checkSelfPermission(this, permission.RECORD_AUDIO)
                != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(
                    this,
                    new String[]{permission.RECORD_AUDIO, permission.MODIFY_AUDIO_SETTINGS},
                    REQ_RECORD_AUDIO
            );
        }
    }
}
