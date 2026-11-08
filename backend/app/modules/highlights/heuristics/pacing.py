class SpeechPacingHeuristic:
    """
    Evaluates speech density and rhythm without applying English word density
    assumptions to agglutinative Tamil dialogue.
    """

    def evaluate(self, total_words: int, duration_seconds: float, language: str = "ta-en") -> float:
        if duration_seconds <= 0:
            return 50.0

        wps = total_words / duration_seconds

        if language == "ta":
            # Tamil: Agglutinative morphology. Natural pacing is 1.2 to 2.2 words per second.
            # Optimal around 1.6 wps.
            if 1.2 <= wps <= 2.2:
                score = 85.0 + (wps * 4.0)
            elif wps < 1.0:
                score = 65.0  # Slow pauses
            else:
                score = 75.0  # Fast compound speech
        elif language == "ta-en":
            # Tanglish: Hybrid code-switching. Target 1.6 to 2.6 wps.
            if 1.6 <= wps <= 2.6:
                score = 85.0 + (wps * 3.5)
            elif wps < 1.3:
                score = 65.0
            else:
                score = 75.0
        else:
            # English: Optimal speech rate 2.2 to 3.2 words per second.
            if 2.2 <= wps <= 3.2:
                score = 85.0 + (wps * 3.0)
            elif wps < 1.8:
                score = 60.0
            else:
                score = 75.0

        return min(98.0, max(50.0, score))
