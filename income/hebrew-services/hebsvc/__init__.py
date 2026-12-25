"""Toolbelt for Hebrew subtitle, Office RTL and app-strings work.

Modules:
  bidi        Hebrew detection and RLM (U+200F) helpers
  srt         SRT parse / validate / renumber / shift / cut / regroup / merge translation
  office_rtl  .docx and .pptx right-to-left repair with a change report
  strings     JSON, Android strings.xml and iOS .strings: extract, re-insert, placeholder check
  sheet       two-text-column CSV sheets shared by the modules above
  transcribe  optional Hebrew transcription with faster-whisper (model injected or loaded lazily)

There is no machine translator here: a person writes or checks every target line.
"""

__version__ = "1.0.0"
