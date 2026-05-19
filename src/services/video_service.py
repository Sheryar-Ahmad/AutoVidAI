from moviepy.editor import TextClip

def generate_video(request: dict):
    text = request.get("text", "No text provided")
    duration = request.get("duration", 5)

    clip = TextClip(text, fontsize=70, color='white', bg_color='black').set_duration(duration)
    output_file = "output.mp4"
    clip.write_videofile(output_file, fps=24)

    return {"file": output_file, "status": "video_generated"}
