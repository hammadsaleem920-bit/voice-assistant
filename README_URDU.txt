J.A.R.V.I.S. — FUTURISTIC AI ASSISTANT
======================================

WHAT CHANGED
------------
The existing Python assistant and its backend have been preserved.
The desktop interface has been upgraded into a JARVIS-inspired dashboard:

- Animated holographic digital face in the center.
- Cyan/blue circular HUD rings, orbiting particles and facial details.
- Natural idle movement and periodic eye blink.
- Listening state with animated sound rings.
- Thinking state with rotating orbital particles.
- Typing/generation state while Groq streams the answer into chat.
- Speaking state and waveform while the existing Edge TTS audio is actually playing.
- More reliable Windows MP3 playback using native Windows MCI, with pygame as a fallback.
- Typed chatbot replies are automatically spoken; voice replies continue to use the same TTS path.
- Error state with red warning styling.
- Futuristic live chat panel, message labels, scroll area and input.
- Enter key sends a message; Send, Stop Voice, Clear Chat and Power Off remain available.
- Existing saved chat history is loaded from chat_history.json.
- Longer, context-aware answers when the user asks for details.
- Fixed empty "..." replies: streamed Groq text is preserved even if TTS/audio playback fails.
- Increased voice response token allowance and recent conversation context.

IMPORTANT ANIMATION NOTE
------------------------
The face is a custom animated 2D holographic avatar drawn with Tkinter Canvas.
Its state is connected to the real assistant status and real Edge TTS playback.
The mouth animation is a speaking-state visual pulse; it is NOT phoneme-level
or camera-grade real lip-sync. No fake audio is played.

PRESERVED BACKEND
-----------------
- Groq API integration and model fallback configuration.
- Faster-Whisper Urdu/English speech recognition.
- Edge TTS Urdu/English voice output.
- Microphone capture and interruption/stop behavior.
- Existing local timer, time and date commands.
- Existing chat history and delete-history function.
- Existing microphone and Groq diagnostic scripts.

WINDOWS QUICK START
-------------------
1. Extract the ZIP using Windows "Extract All".
2. Open the extracted folder.
3. Double-click START_ASSISTANT.bat.
4. On first run, Python 3.11 or 3.12 and an internet connection are required.
   The launcher creates .venv and installs requirements automatically.
5. If .env is created and Notepad opens, paste your own Groq key after
   GROQ_API_KEY=, save the file, then double-click START_ASSISTANT.bat again.
6. The first launch may download the Faster-Whisper model. Wait for it to finish.
7. The JARVIS window will open. Type in the chat box or speak when listening.

NEXT RUN
--------
Double-click START_ASSISTANT.bat. You do not need to open VS Code.

TROUBLESHOOTING
---------------
- Python not found: install Python 3.11/3.12 and enable "Add Python to PATH".
- Groq authentication/model issue: check .env and run CHECK_GROQ.bat.
- Microphone issue: run MIC_TEST.bat and check Windows microphone permissions.
- No voice output: check Windows output device, internet and Edge TTS connectivity. The app now tries native Windows MP3 playback first and pygame as a fallback; any playback failure is shown in the chat.
- Do not share your .env file; it contains your private API key.

LIMITATIONS / TEST STATUS
-------------------------
The Python source has passed a syntax compilation check. The project has not
been run on your Windows machine in this environment, so microphone hardware,
speaker playback, Groq account access and live UI behavior still need a local
test on your PC.
