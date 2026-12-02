package app.librolab.mobile;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.GeolocationPermissions;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.PermissionRequest;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.Collections;

public final class MainActivity extends Activity {
    private static final int FILE_CHOOSER_REQUEST = 701;
    private static final int LOCATION_REQUEST = 702;
    private static final String ASSET_HOST = "localhost";
    private WebView webView;
    private ValueCallback<Uri[]> fileCallback;
    private GeolocationPermissions.Callback locationCallback;
    private String locationOrigin;

    private boolean isLibroLabOrigin(String origin) {
        Uri uri = Uri.parse(origin);
        int port = uri.getPort();
        return "http".equals(uri.getScheme())
                && ASSET_HOST.equalsIgnoreCase(uri.getHost())
                && (port == -1 || port == 80)
                && uri.getUserInfo() == null;
    }

    private WebResourceResponse loadBundledAsset(Uri uri) {
        if (!"http".equals(uri.getScheme()) || !ASSET_HOST.equalsIgnoreCase(uri.getHost())) {
            return null;
        }
        String path = uri.getPath();
        if (path == null || !path.startsWith("/assets/")) {
            return notFound();
        }
        String asset = path.substring("/assets/".length());
        if (!asset.equals("index.html")
                && !asset.equals("app.js")
                && !asset.equals("api-config.js")
                && !asset.equals("manifest.webmanifest")
                && !asset.equals("sw.js")
                && !asset.equals("icons/librolab.svg")
                && !asset.equals("brand/librolab-logo.svg")
                && !asset.equals("three.min.js")
                && !asset.equals("three-scene.js")
                && !asset.equals("cover-wild.jpg")
                && !asset.equals("cover-design.jpg")
                && !asset.equals("cover-algorithms.jpg")
                && !asset.equals("cover-money.jpg")) {
            return notFound();
        }
        String mimeType;
        if (asset.endsWith(".html")) {
            mimeType = "text/html";
        } else if (asset.endsWith(".js")) {
            mimeType = "application/javascript";
        } else if (asset.endsWith(".svg")) {
            mimeType = "image/svg+xml";
        } else if (asset.endsWith(".webmanifest")) {
            mimeType = "application/manifest+json";
        } else if (asset.endsWith(".jpg")) {
            mimeType = "image/jpeg";
        } else if (asset.endsWith(".wasm")) {
            mimeType = "application/wasm";
        } else if (asset.endsWith(".gz")) {
            mimeType = "application/gzip";
        } else {
            mimeType = "application/octet-stream";
        }
        try {
            return new WebResourceResponse(mimeType, "UTF-8", getAssets().open(asset));
        } catch (IOException exception) {
            return notFound();
        }
    }

    private WebResourceResponse notFound() {
        return new WebResourceResponse(
                "text/plain",
                "UTF-8",
                404,
                "Not Found",
                Collections.<String, String>emptyMap(),
                new ByteArrayInputStream(new byte[0]));
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        // The app is light-only; keep system bars the same paper color as the UI.
        int systemBarsColor = android.graphics.Color.rgb(247, 244, 236);
        getWindow().setStatusBarColor(systemBarsColor);
        getWindow().setNavigationBarColor(systemBarsColor);
        getWindow().getDecorView().setSystemUiVisibility(
                android.view.View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
                        | android.view.View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);

        webView = new WebView(this);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setGeolocationEnabled(true);
        // Gallery/camera choosers return content:// (and sometimes file://) URIs.
        // The WebView needs these enabled to hand the chosen image to JavaScript.
        settings.setAllowFileAccess(true);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setAllowContentAccess(true);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSupportZoom(false);
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (isLibroLabOrigin(uri.toString())) {
                    return false;
                }
                String scheme = uri.getScheme();
                if ("tel".equalsIgnoreCase(scheme) || "mailto".equalsIgnoreCase(scheme)
                        || "http".equalsIgnoreCase(scheme) || "https".equalsIgnoreCase(scheme)) {
                    try {
                        startActivity(Intent.createChooser(
                                new Intent(Intent.ACTION_VIEW, uri), "Open link"));
                    } catch (android.content.ActivityNotFoundException ignored) {
                        // No handler installed; swallow the navigation.
                    }
                }
                return true;
            }

            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return loadBundledAsset(request.getUrl());
            }
        });
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onPermissionRequest(final PermissionRequest request) {
                if (isLibroLabOrigin(request.getOrigin().toString())) {
                    request.grant(request.getResources());
                } else {
                    request.deny();
                }
            }

            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                    FileChooserParams params) {
                if (fileCallback != null) {
                    fileCallback.onReceiveValue(null);
                }
                fileCallback = callback;
                // Use a plain image picker instead of WebView's chooser intent:
                // the latter is unreliable for multiple content:// images on phones.
                Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                intent.setType("image/*");
                intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION
                        | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
                try {
                    startActivityForResult(Intent.createChooser(intent, "Choose book photos"), FILE_CHOOSER_REQUEST);
                    return true;
                } catch (android.content.ActivityNotFoundException exception) {
                    fileCallback = null;
                    callback.onReceiveValue(null);
                    return false;
                }
            }

            @Override
            public void onGeolocationPermissionsShowPrompt(
                    String origin, GeolocationPermissions.Callback callback) {
                if (!isLibroLabOrigin(origin)) {
                    callback.invoke(origin, false, false);
                    return;
                }
                if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)
                                == PackageManager.PERMISSION_GRANTED
                        || checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)
                                == PackageManager.PERMISSION_GRANTED) {
                    callback.invoke(origin, true, false);
                    return;
                }
                locationOrigin = origin;
                locationCallback = callback;
                requestPermissions(
                        new String[] {
                            Manifest.permission.ACCESS_COARSE_LOCATION,
                            Manifest.permission.ACCESS_FINE_LOCATION
                        },
                        LOCATION_REQUEST);
            }
        });
        setContentView(webView);
        webView.loadUrl("http://" + ASSET_HOST + "/assets/index.html");
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                        != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(
                    new String[] { Manifest.permission.POST_NOTIFICATIONS }, 703);
        }
    }

    @Override
    public void onRequestPermissionsResult(
            int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == LOCATION_REQUEST && locationCallback != null) {
            boolean granted = false;
            for (int result : grantResults) {
                if (result == PackageManager.PERMISSION_GRANTED) {
                    granted = true;
                    break;
                }
            }
            locationCallback.invoke(locationOrigin, granted, false);
            locationCallback = null;
            locationOrigin = null;
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == FILE_CHOOSER_REQUEST && fileCallback != null) {
            java.util.List<Uri> picked = new java.util.ArrayList<>();
            if (resultCode == RESULT_OK && data != null) {
                if (data.getClipData() != null) {
                    for (int i = 0; i < data.getClipData().getItemCount(); i++) {
                        Uri uri = data.getClipData().getItemAt(i).getUri();
                        if (uri != null) {
                            try {
                                getContentResolver().takePersistableUriPermission(
                                        uri, Intent.FLAG_GRANT_READ_URI_PERMISSION);
                            } catch (SecurityException ignored) {
                                // Some providers do not allow persisting; in-memory access still works.
                            }
                            picked.add(uri);
                        }
                    }
                } else if (data.getData() != null) {
                    Uri uri = data.getData();
                    try {
                        getContentResolver().takePersistableUriPermission(
                                uri, Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    } catch (SecurityException ignored) { }
                    picked.add(uri);
                }
            }
            fileCallback.onReceiveValue(picked.toArray(new Uri[0]));
            fileCallback = null;
        }
    }

    @Override
    protected void onPause() {
        if (webView != null) {
            webView.evaluateJavascript("window.stopChatPolling && window.stopChatPolling(); window.stopLiveUpdates && window.stopLiveUpdates()", null);
            webView.onPause();
        }
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (webView != null) webView.onResume();
    }

    @Override
    protected void onDestroy() {
        if (webView != null) {
            webView.evaluateJavascript("window.stopChatPolling && window.stopChatPolling(); window.stopLiveUpdates && window.stopLiveUpdates()", null);
            webView.destroy();
        }
        webView = null;
        fileCallback = null;
        locationCallback = null;
        super.onDestroy();
    }

    @Override
    public void onBackPressed() {
        if (webView == null) {
            super.onBackPressed();
            return;
        }
        webView.evaluateJavascript(
                "(function(){return window.librolabHandleBack ? window.librolabHandleBack() : false;})()",
                new ValueCallback<String>() {
                    @Override
                    public void onReceiveValue(String handled) {
                        if (!"true".equals(handled)) {
                            MainActivity.super.onBackPressed();
                        }
                    }
                });
    }
}
