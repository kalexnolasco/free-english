package com.kalexnolasco.freeenglish;

import android.net.Uri;
import android.os.Bundle;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import com.getcapacitor.BridgeActivity;
import com.getcapacitor.BridgeWebViewClient;
import java.io.IOException;
import java.io.InputStream;
import java.util.HashMap;
import java.util.Map;

/**
 * The web app is a multi-page site (/leccion/, /practicar/, ...), but Capacitor's local server answers every path
 * without a dot with the home page, as single-page apps want. This client serves a folder's own index.html instead,
 * straight from the bundled assets, and leaves everything else to Capacitor.
 */
public class MainActivity extends BridgeActivity {

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        bridge.setWebViewClient(
            new BridgeWebViewClient(bridge) {
                @Override
                public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                    WebResourceResponse page = folderPage(request.getUrl());
                    return page != null ? page : super.shouldInterceptRequest(view, request);
                }
            }
        );
    }

    private WebResourceResponse folderPage(Uri url) {
        String path = url.getPath();
        if (!"localhost".equals(url.getHost()) || path == null || path.equals("/") || !path.endsWith("/") || path.contains("..")) {
            return null;
        }
        try {
            InputStream html = getAssets().open("public" + path + "index.html");
            Map<String, String> headers = new HashMap<>();
            headers.put("Cache-Control", "no-cache");
            return new WebResourceResponse("text/html", "UTF-8", 200, "OK", headers, html);
        } catch (IOException missing) {
            return null; // not a page of the site: Capacitor decides
        }
    }
}
