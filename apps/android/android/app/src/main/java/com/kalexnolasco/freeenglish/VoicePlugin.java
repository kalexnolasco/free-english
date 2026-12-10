package com.kalexnolasco.freeenglish;

import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.os.Bundle;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * The phone's own text-to-speech voice. Android's WebView has no Web Speech API, so without this every phrase with no
 * recorded clip would be silent in the app. The web side is apps/web/src/scripts/voice.ts.
 *
 * speak({id, text, lang, rate}) resolves when the phrase ends and rejects with the code NO_VOICE (no English voice on
 * this phone), STOPPED or FAILED. Events: "start" {id} and "range" {id, start}, the character being said.
 */
@CapacitorPlugin(name = "Voice")
public class VoicePlugin extends Plugin {

    private TextToSpeech tts;
    private volatile boolean ready = false;
    private final Map<String, PluginCall> pending = new ConcurrentHashMap<>();

    @Override
    public void load() {
        start(() -> {});
    }

    /** Connect to the phone's voice, then act. Also how a voice installed while the app was open is found. */
    private void start(Runnable then) {
        if (tts != null) tts.shutdown();
        ready = false;
        tts = new TextToSpeech(getContext(), status -> {
            ready = status == TextToSpeech.SUCCESS;
            if (ready) listen();
            then.run();
        });
    }

    private void listen() {
        tts.setOnUtteranceProgressListener(
            new UtteranceProgressListener() {
                @Override
                public void onStart(String id) {
                    notifyListeners("start", new JSObject().put("id", id));
                }

                @Override
                public void onRangeStart(String id, int start, int end, int frame) {
                    notifyListeners("range", new JSObject().put("id", id).put("start", start));
                }

                @Override
                public void onDone(String id) {
                    PluginCall call = pending.remove(id);
                    if (call != null) call.resolve();
                }

                @Override
                public void onStop(String id, boolean interrupted) {
                    fail(id, "STOPPED");
                }

                @Override
                public void onError(String id) {
                    fail(id, "FAILED");
                }

                @Override
                public void onError(String id, int code) {
                    fail(id, "FAILED");
                }
            }
        );
    }

    @PluginMethod
    public void speak(PluginCall call) {
        if (ready) say(call);
        else start(() -> say(call));
    }

    /** Android's own text-to-speech settings, to install an English voice. */
    @PluginMethod
    public void settings(PluginCall call) {
        try {
            getActivity().startActivity(new Intent("com.android.settings.TTS_SETTINGS"));
            ready = false; // whatever is installed there is picked up on the next phrase
            call.resolve();
        } catch (ActivityNotFoundException missing) {
            call.reject("this phone has no text-to-speech settings", "NO_SETTINGS");
        }
    }

    private void say(PluginCall call) {
        String id = call.getString("id", "");
        String text = call.getString("text", "");
        if (!ready || tts.setLanguage(Locale.forLanguageTag(call.getString("lang", "en-US"))) < TextToSpeech.LANG_AVAILABLE) {
            call.reject("no English voice on this phone", "NO_VOICE");
            return;
        }
        tts.setSpeechRate(call.getFloat("rate", 1f));
        pending.put(id, call);
        if (tts.speak(text, TextToSpeech.QUEUE_FLUSH, new Bundle(), id) == TextToSpeech.ERROR) fail(id, "FAILED");
    }

    @PluginMethod
    public void stop(PluginCall call) {
        tts.stop();
        call.resolve();
    }

    private void fail(String id, String code) {
        PluginCall call = pending.remove(id);
        if (call != null) call.reject("the phrase was not said to the end", code);
    }

    @Override
    protected void handleOnPause() {
        tts.stop();
    }

    @Override
    protected void handleOnDestroy() {
        tts.shutdown();
    }
}
