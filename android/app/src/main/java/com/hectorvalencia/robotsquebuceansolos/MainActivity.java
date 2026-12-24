package com.hectorvalencia.robotsquebuceansolos;

import android.Manifest;
import android.app.Activity;
import android.app.DownloadManager;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;

/**
 * Robots que Bucean Solos v1.2 — © 2026 Héctor Valencia.
 * WebView con la PWA en assets (funciona sin conexión con los datos guardados).
 * Google/Facebook no aceptan iniciar sesión dentro de un WebView, así que esos
 * accesos abren la versión web segura en el navegador del teléfono.
 * Los enlaces externos (fuentes, DOI, WhatsApp) salen a su app/navegador.
 */
public class MainActivity extends Activity {
    private static final String WEB_URL =
            "https://elthorvalencia-collab.github.io/robots-que-bucea-solos-app/";
    private static final int REQ_FILE = 1001;
    private static final int REQ_NOTIFICATIONS = 1002;

    private WebView web;
    private ValueCallback<Uri[]> fileCallback;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        web = new WebView(this);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        web.addJavascriptInterface(new Downloader(), "AndroidDownloader");

        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                                             FileChooserParams params) {
                if (fileCallback != null) fileCallback.onReceiveValue(null);
                fileCallback = callback;
                Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("image/*");
                try {
                    startActivityForResult(
                            Intent.createChooser(intent, "Elige una foto"), REQ_FILE);
                } catch (Exception e) {
                    fileCallback = null;
                    return false;
                }
                return true;
            }
        });

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri url = request.getUrl();
                String scheme = url.getScheme();
                if ("file".equals(scheme) || "blob".equals(scheme)
                        || "data".equals(scheme) || "about".equals(scheme)) {
                    return false;
                }
                // Inicio de sesión con Google/Facebook: fuera del WebView,
                // en la versión web segura abierta en el navegador.
                if (isAuthUrl(url)) {
                    openExternal(Uri.parse(WEB_URL));
                    return true;
                }
                // Todo lo demás externo (fuentes, DOI, tel:, mailto:, WhatsApp…)
                // sale a su app o al navegador; la app se queda en su pantalla.
                openExternal(url);
                return true;
            }
        });

        web.setDownloadListener((url, userAgent, contentDisposition, mimeType, contentLength) -> {
            String name = URLUtil.guessFileName(url, contentDisposition, mimeType);
            if (url.startsWith("blob:") || url.startsWith("data:")) {
                // Archivos generados por la app (imagen/tarjeta para compartir):
                // nacen como blob:, se pasan a base64 y se guardan en Descargas.
                String js = "(function(){fetch('" + url + "').then(r=>r.blob()).then(b=>{"
                        + "var fr=new FileReader();fr.onload=function(){"
                        + "AndroidDownloader.saveBase64(fr.result.split(',')[1],'" + name + "','" + mimeType + "')};"
                        + "fr.readAsDataURL(b)}).catch(function(){})})()";
                web.evaluateJavascript(js, null);
            } else {
                try {
                    DownloadManager.Request req = new DownloadManager.Request(Uri.parse(url));
                    req.setNotificationVisibility(
                            DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
                    req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name);
                    ((DownloadManager) getSystemService(DOWNLOAD_SERVICE)).enqueue(req);
                    Toast.makeText(this, "Descargando " + name, Toast.LENGTH_SHORT).show();
                } catch (Exception e) {
                    openExternal(Uri.parse(url));
                }
            }
        });

        setContentView(web);
        if (savedInstanceState == null) {
            web.loadUrl("file:///android_asset/index.html");
        } else {
            web.restoreState(savedInstanceState);
        }

        // Permiso de notificaciones (Android 13+): avisos de la app si el
        // usuario los activa; sin permiso la app funciona igual.
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                        != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(
                    new String[]{Manifest.permission.POST_NOTIFICATIONS}, REQ_NOTIFICATIONS);
        }
    }

    /** ¿Es una URL de inicio de sesión con Google/Facebook (directa o vía Supabase)? */
    private boolean isAuthUrl(Uri url) {
        String host = url.getHost();
        String path = url.getPath();
        if (host != null && (host.equals("accounts.google.com")
                || host.equals("oauth2.googleapis.com")
                || host.equals("facebook.com")
                || host.endsWith(".facebook.com"))) {
            return true;
        }
        return path != null && path.contains("/auth/v1/authorize");
    }

    private void openExternal(Uri url) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, url));
        } catch (Exception ignored) {
            // Sin app que abra el enlace: no pasa nada, la app sigue en su pantalla.
        }
    }

    /** Guarda archivos generados por la app en la carpeta Descargas. */
    public class Downloader {
        @JavascriptInterface
        public void saveBase64(String base64, String name, String mimeType) {
            runOnUiThread(() -> {
                try {
                    byte[] bytes = Base64.decode(base64, Base64.DEFAULT);
                    String safeName = (name == null || name.isEmpty())
                            ? "robots-que-bucea-solos.png"
                            : name.replaceAll("[^A-Za-z0-9._-]", "_");
                    if (Build.VERSION.SDK_INT >= 29) {
                        ContentValues values = new ContentValues();
                        values.put(MediaStore.Downloads.DISPLAY_NAME, safeName);
                        values.put(MediaStore.Downloads.MIME_TYPE,
                                mimeType == null ? "image/png" : mimeType);
                        Uri uri = getContentResolver().insert(
                                MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
                        try (OutputStream out = getContentResolver().openOutputStream(uri)) {
                            out.write(bytes);
                        }
                    } else {
                        File dir = getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
                        try (FileOutputStream out = new FileOutputStream(new File(dir, safeName))) {
                            out.write(bytes);
                        }
                    }
                    Toast.makeText(MainActivity.this,
                            "Guardado en Descargas: " + safeName,
                            Toast.LENGTH_LONG).show();
                } catch (Exception e) {
                    Toast.makeText(MainActivity.this,
                            "No se pudo guardar. Intenta otra vez.",
                            Toast.LENGTH_LONG).show();
                }
            });
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_FILE && fileCallback != null) {
            Uri[] result = null;
            if (resultCode == RESULT_OK && data != null && data.getData() != null) {
                result = new Uri[]{data.getData()};
            }
            fileCallback.onReceiveValue(result);
            fileCallback = null;
        }
    }

    @Override
    protected void onPause() {
        if (web != null) web.onPause();
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (web != null) web.onResume();
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        if (web != null) web.saveState(outState);
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }
}
