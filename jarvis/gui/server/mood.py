"""
The user's mood (from what they say), held steady and handed to the AI's
personality prompt and the HUD. Split out of messages.py.
"""

import logging

from jarvis.gui.mood_engine import MoodTracker
from jarvis.gui.mood_engine import detect_mood_from_text as _detect_mood_from_text

_log = logging.getLogger(__name__)


class MoodMixin:
    """Mood tracking.

    Part of JARVISWebSocketServer (see jarvis/gui/websocket_server.py).
    """

    def _update_mood(self, text: str) -> str:
        """Track the user's mood and hand it to the AI's personality prompt.

        The mood used to be detected but never reached the AI (nothing set
        perception.current_mood, which the knowledge layer reads), so replies
        never adapted. The Emotion switch off means no mood at all.
        """
        tracker = getattr(self, '_mood_tracker', None)
        if tracker is None:
            tracker = self._mood_tracker = MoodTracker()
        if getattr(self, 'emotion_enabled', True):
            detected = _detect_mood_from_text(text, emotion_enabled=True,
                                              emotion_detector=self.emotion_detector)
            mood = tracker.observe(detected)
        else:
            mood = tracker.observe('neutral', now=float('inf'))
        previous = getattr(self, 'current_emotion', None) or 'neutral'
        self.current_emotion = mood
        if mood != previous:
            _log.info(f"[MOOD] {previous} -> {mood}")
            sm = getattr(self, 'state_manager', None)
            if sm is not None:
                sm.update_mood(mood, 0.7)
        targets = [getattr(self, 'hud_perception', None)]
        try:
            from jarvis.core.services import peek
            from jarvis.core.knowledge import KnowledgeLayer
            kl = peek(KnowledgeLayer)
            targets.append(getattr(kl, 'perception', None) if kl else None)
        except Exception:
            _log.debug("Ignored error", exc_info=True)
        for p in targets:
            if p is not None:
                p.current_mood = None if mood == 'neutral' else mood
        return mood
