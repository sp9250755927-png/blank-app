import os
import shutil
import subprocess
import time
import requests
import streamlit as st

st.set_page_config(page_title="1-Min Scene Merger App", layout="centered")

st.title("🎬 1-Minute Video Scene Generator & Merger")
st.write("10 ya 20 second ke clips banaiye (2 se 5 clips) aur unhe jodkar 1 minute tak ka video taiyaar karein.")

hf_token = st.text_input(
    "Hugging Face API Token (hf_...)",
    type="password",
    help="Apna Hugging Face token yahan daalein"
)

model_id = st.text_input(
    "Video Model ID",
    value="ali-vilab/text-to-video-ms-1.7b",
    help="Compatible Hugging Face text-to-video model ID"
)

clip_sec = st.selectbox(
    "Ek clip ki lambai (seconds mein)",
    options=[10, 20],
    index=1,
    help="10 sec ya 20 sec chunein"
)

num_clips = st.slider(
    "Kitne clips banane hain?",
    min_value=1,
    max_value=5,
    value=3,
    help="20 sec x 3 clips = 60 sec (1 minute)"
)

prompt = st.text_area(
    "Video / Scene Prompt (English mein likhna behtar hota hai)",
    placeholder="A boy walking through a neon rainy street, cinematic camera, smooth motion...",
    height=100
)

if "clips" not in st.session_state:
    st.session_state.clips = []
if "merged_video" not in st.session_state:
    st.session_state.merged_video = None


def generate_clip(token: str, model: str, base_prompt: str, idx: int, total: int, sec: int):
    url = f"https://api-inference.huggingface.co/models/{model}"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "inputs": f"{base_prompt}. Part {idx} of {total}, {sec} seconds scene."
    }

    for _ in range(3):
        resp = requests.post(url, headers=headers, json=payload, timeout=180)
        if resp.status_code == 200:
            ctype = resp.headers.get("content-type", "")
            if "video" in ctype or "octet-stream" in ctype or len(resp.content) > 10000:
                fname = f"clip_{idx}_{int(time.time())}.mp4"
                with open(fname, "wb") as f:
                    f.write(resp.content)
                return fname, None
            return None, f"Unexpected response: {resp.text[:250]}"
        elif resp.status_code == 503:
            st.info(f"Clip {idx} ke liye model load ho raha hai... 15 sec baad dobara koshish.")
            time.sleep(15)
        else:
            return None, f"Error {resp.status_code}: {resp.text[:250]}"

    return None, "Time out ya model busy hai. Thodi der baad try karein."


def merge_clips(clip_files, out_name="final_1min_video.mp4"):
    if len(clip_files) < 2:
        return clip_files[0] if clip_files else None, None

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return None, "Is environment mein ffmpeg nahi mila. Aap neeche diye gaye individual clips download kar sakte hain."

    list_file = "clips_list.txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for path in clip_files:
            safe_path = os.path.abspath(path).replace("'", "'\\''")
            f.write(f"file '{safe_path}'\n")

    cmd = [
        ffmpeg_bin,
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", list_file,
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        out_name
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(out_name):
        return out_name, None
    return None, f"Clips jodne mein error aaya: {res.stderr[-250:]}"


if st.button("🚀 Clips Generate Karein Aur Jodein"):
    if not hf_token.strip():
        st.error("Pehle Hugging Face API Token daalein.")
    elif not prompt.strip():
        st.error("Pehle prompt likhein.")
    else:
        st.session_state.clips = []
        st.session_state.merged_video = None

        pbar = st.progress(0)
        status = st.empty()

        for i in range(1, num_clips + 1):
            status.write(f"Clip {i} / {num_clips} ({clip_sec}s) ban raha hai...")
            clip_path, err = generate_clip(
                hf_token.strip(),
                model_id.strip(),
                prompt.strip(),
                i,
                num_clips,
                clip_sec
            )
            if err:
                st.warning(f"Clip {i} ruk gaya: {err}")
                break
            st.session_state.clips.append(clip_path)
            pbar.progress(int((i / num_clips) * 80))

        if len(st.session_state.clips) >= 2:
            status.write("Sabhi clips ko jodkar final video banaya ja raha hai...")
            merged_path, merge_err = merge_clips(st.session_state.clips)
            if merge_err:
                st.info(merge_err)
            else:
                st.session_state.merged_video = merged_path

        pbar.progress(100)
        status.write("Kaam poora hua!")


if st.session_state.merged_video and os.path.exists(st.session_state.merged_video):
    st.subheader("✅ Juda Hua Video (Merged Video)")
    st.video(st.session_state.merged_video)
    with open(st.session_state.merged_video, "rb") as f:
        st.download_button(
            "Final Video Download Karein",
            data=f,
            file_name="merged_video.mp4",
            mime="video/mp4",
            key="dl_merged"
        )

if st.session_state.clips:
    st.subheader("🎞️ Generated Clips")
    for idx, cpath in enumerate(st.session_state.clips, start=1):
        st.write(f"**Clip {idx}**")
        if os.path.exists(cpath):
            st.video(cpath)
            with open(cpath, "rb") as f:
                st.download_button(
                    f"Clip {idx} Download Karein",
                    data=f,
                    file_name=os.path.basename(cpath),
                    mime="video/mp4",
                    key=f"dl_clip_{idx}_{cpath}"
)
            
