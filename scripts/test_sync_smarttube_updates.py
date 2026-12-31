"""Regression coverage for the guarded SmartTube ExoPlayer conflict resolver."""

import unittest
from sync_smarttube_updates import merge_relaytube_exoplayer_diagnostics


LEGACY_RESET = """        mSabrLiveManifest = null; // set by the sabr live only
        mSabrLiveSeekBlocked = false;
        mSabrLiveStartPending = false;
"""
MODERN_MANIFEST = (
    "        mSabrManifest = mediaSource instanceof SabrMediaSource ? "
    "((SabrMediaSource) mediaSource).getManifest() : null;\n"
)
SOURCE_SIGNATURE = "    private void openMediaSource(MediaSource mediaSource) {\n"
PLAYER_RESET = (
    "        resetPlayerState(); // fixes occasional video artifacts and problems with quality switching\n"
)
RELAYTUBE_MARKERS = (
    "mPrepareStartedAtMs\n"
    "Playback startup: prepare requested\n"
    "Playback startup: ready in \n"
    "elapsedSincePrepare(long nowMs)\n"
)
BASE = (
    "import android.os.Build.VERSION;\n"
    "    private Runnable mOnVideoLoaded;\n"
    + SOURCE_SIGNATURE
    + PLAYER_RESET
    + '        setQualityInfo("");\n\n'
    + "        mTrackSelectorManager.setMergedSource(mediaSource instanceof MergingMediaSource);\n"
    + "        mTrackSelectorManager.invalidate();\n"
    + "        mOnSourceChanged = true;\n"
    + "        mEventListener.onSourceChanged(getVideo());\n"
    + MODERN_MANIFEST
    + "        mPlayer.prepare(mediaSource);\n"
    + "    }\n"
    + '        Log.d(TAG, "onTracksChanged: start: groups length: " + trackGroups.length);\n'
    + '        Log.e(TAG, "onPlayerError: " + error);\n'
    + "        boolean isBuffering = Player.STATE_BUFFERING == playbackState && playWhenReady;\n"
    + "    @Override\n    public void onPositionDiscontinuity(int reason) {\n"
)


class ExoPlayerDiagnosticsMergeTests(unittest.TestCase):
    def resolve(self, source):
        return merge_relaytube_exoplayer_diagnostics(source, RELAYTUBE_MARKERS)

    def test_modern_source_lifecycle_and_diagnostics(self):
        result = self.resolve(BASE)
        self.assertEqual(result.count(MODERN_MANIFEST), 1)
        self.assertNotIn(LEGACY_RESET, result)
        self.assertEqual(result.count("mPrepareStartedAtMs = SystemClock.elapsedRealtime();"), 1)
        self.assertLess(result.index("mPrepareStartedAtMs = SystemClock.elapsedRealtime();"), result.index(PLAYER_RESET))
        self.assertLess(result.index(MODERN_MANIFEST), result.index("mPlayer.prepare(mediaSource);"))
        self.assertIn("Playback startup: ready in ", result)
        self.assertEqual(self.resolve(result), result)

    def test_legacy_source_resets_still_preserved(self):
        source = BASE.replace(SOURCE_SIGNATURE, SOURCE_SIGNATURE + LEGACY_RESET).replace(MODERN_MANIFEST, "")
        result = self.resolve(source)
        self.assertEqual(result.count(LEGACY_RESET), 1)
        self.assertLess(result.index(LEGACY_RESET), result.index("mPrepareStartedAtMs = SystemClock.elapsedRealtime();"))
        self.assertLess(result.index("mPrepareStartedAtMs = SystemClock.elapsedRealtime();"), result.index(PLAYER_RESET))

    def test_crlf_preserved(self):
        source = BASE.replace("\n", "\r\n")
        result = self.resolve(source)
        self.assertEqual(result.count("\r\n"), result.count("\n"))

    def test_changed_or_ambiguous_source_layout_refused(self):
        invalid = (
            BASE.replace(MODERN_MANIFEST, ""),
            BASE.replace(MODERN_MANIFEST, MODERN_MANIFEST.replace("mSabrManifest", "otherManifest")),
            BASE + SOURCE_SIGNATURE,
        )
        for source in invalid:
            with self.subTest(source=source):
                with self.assertRaisesRegex(RuntimeError, "source reset"):
                    self.resolve(source)

    def test_partial_diagnostics_refused(self):
        with self.assertRaisesRegex(RuntimeError, "startup diagnostics are partial"):
            self.resolve(BASE + "mPrepareStartedAtMs")


if __name__ == "__main__":
    unittest.main()
