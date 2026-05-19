def generate(data: dict):
    text = data.get("text", "")
    style = data.get("style", "")
    duration = data.get("duration", 0)
    return {
        "status": "success",
        "message": f"Video generated with text={text}, style={style}, duration={duration}"
    }
