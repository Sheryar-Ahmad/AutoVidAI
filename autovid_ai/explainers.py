"""Original, source-backed narration and shot plans for technical explainers."""

import re

DRONE_TOPIC = "How does a drone stay in the air?"
DRONE_SOURCES = (
    "https://www.nasa.gov/wp-content/uploads/2020/05/aam-science-behind-quadcopters-student-guide_1.pdf\n"
    "https://www.nasa.gov/aeronautics/exploring-drone-aerodynamics-with-computers/"
)
DRONE_SHOTS = [
    ("reveal", "FOUR ROTORS. ONE BALANCING ACT.",
     "How can a drone hang in the air without wings? Four spinning propellers keep making tiny corrections. Here is the simple idea."),
    ("thrust", "PUSH AIR DOWN. GET PUSHED UP.",
     "Each propeller pushes air downward. The reaction pushes the drone upward. When total upward thrust balances weight, the drone can hover."),
    ("balance", "CHANGE THRUST. CHANGE HEIGHT.",
     "To climb, the motors increase total thrust. To descend, they reduce it. The controller coordinates the motors rather than simply switching them on."),
    ("tilt", "TILT REDIRECTS THE THRUST.",
     "To move forward, the drone tilts. Its thrust now points partly forward, so it accelerates horizontally while still supporting its weight."),
    ("inside", "POWER + SENSORS + CONTROL.",
     "Inside, a battery powers the motors. A flight controller uses motion sensors to estimate the drone's orientation and adjust motor commands."),
    ("feedback", "SENSE. COMPARE. CORRECT.",
     "Those adjustments happen repeatedly as the aircraft moves. Stable flight comes from feedback: sense the motion, compare it with the target, and correct."),
]
DRONE_SCRIPT = "\n\n".join(shot[2] for shot in DRONE_SHOTS)
PRESENTATIONS = ["Footage & cards", "Fast visual explainer", "Animated drone explainer"]


def plan_scenes(script, topic, presentation="Footage & cards"):
    """Keep narration and visual intent together rather than cycling unrelated clips."""
    if presentation == "Animated drone explainer":
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", script.strip()) if p.strip()]
        if len(paragraphs) != len(DRONE_SHOTS):
            raise ValueError("The drone animation has six scenes. Keep six narration paragraphs, or select another visual mode.")
        return [{"text": text, "animation": shot[0], "heading": shot[1], "query": "", "visual": f"Original animated drone: {shot[0]}"}
                for shot, text in zip(DRONE_SHOTS, paragraphs)]
    from .subtitle_engine import chunks
    # Shorter shots keep explanation and visual changes closely aligned.
    parts = chunks(script, max_words=22 if presentation == "Fast visual explainer" else 45)
    stop = {"about", "after", "again", "also", "because", "before", "could", "does", "each", "from", "have", "into", "just", "like", "more", "most", "only", "other", "some", "than", "that", "their", "them", "then", "there", "these", "they", "this", "those", "through", "using", "very", "what", "when", "where", "which", "while", "with", "would", "your"}
    result = []
    for text in parts:
        keywords = [word.lower() for word in re.findall(r"[a-zA-Z]{4,}", text) if word.lower() not in stop]
        query = " ".join(dict.fromkeys(keywords))[:100] or topic[:100]
        result.append({"text": text, "query": query, "visual": "Relevant footage / image: " + query,
                       "heading": text.split(".")[0][:100]})
    return result
