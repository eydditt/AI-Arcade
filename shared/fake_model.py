import json

FAKE_ANSWERS = {
    "mystery": "I was near the library when the lights went out.",
    "kitchen": json.dumps({
        "name": "Garden Rice Bowl",
        "ingredients": ["rice", "carrot", "onion"],
        "instructions": [
            "Cook the rice",
            "Cook the vegetables",
            "Combine and serve"
        ],
        "score": 8,
        "reason": "Balanced ingredients"
    }),
    "quiz": json.dumps({
        "pick": "A",
        "reason": "This is my best answer."
    })
}

def fake_reply(game):
    return FAKE_ANSWERS[game]
