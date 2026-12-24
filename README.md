# Labs Clip Studio

An offline, open-source command-line toolkit for turning a scene-by-scene video plan and already-created clips into a consistent, verified MP4. Designed for educational explainers, short films, and multi-shot AI-video workflows.

**No subscription, API keys, network services, or video-generation credits required.** This project is an editor and production assistant, not a generative AI model. It never generates missing footage and never uploads or publishes your files.

## Features

- Validate a JSON scene plan, clip IDs and exact total frame count.
- Export individual shot prompts, narration text and a frame-accurate edit list.
- Check each clip for availability, video stream and sufficient length.
- Assemble user-provided clips in order; normalize duration, frame rate, dimensions and H.264.
- Optionally add your own narration audio; pad remaining time with silence.
- Reject incompatible aspect ratios by default, avoid stretching, preserve source clips and refuse overwrites.
- Decode and inspect output stream metadata before reporting success.

## Requirements

- Python 3.10 or later (standard library only).
- FFmpeg and ffprobe available on your PATH, including the libx264 encoder.
- Your own locally available, authorized MP4 clips. An optional narration file.

No GPU is needed for the editing pipeline. Encoding time depends on hardware, resolution and duration.

## Quick start

Download this repository, then open a terminal in its folder.

```bash
python pipeline.py validate project.example.json
python pipeline.py export project.example.json exports
python pipeline.py status project.example.json clips
python pipeline.py assemble project.example.json clips output.mp4
```

For real projects, copy the example manifest to `project.json` and fill it with your scene-specific plan. Put the matching clips in a folder named `clips` using each scene ID, for example `001.mp4`. The example manifest is illustrative only, and no footage is included.

To use your own authorized narration:

```bash
python pipeline.py assemble project.json clips output.mp4 --narration voice.wav
```

To allow padding of a mismatched source aspect ratio, explicitly add `--allow-pad`. The default is to reject aspect mismatches rather than crop or distort the picture.

## Manifest format

Each project contains `schema_version: 1`, a unique `project_id`, topic, style, aspect (`9:16` or `16:9`), continuity notes, total_frames and an array of scenes. Each scene contains an ID, an integer number of frames at 30 fps, shot, camera, lighting, motion, prompt and narration (possibly empty). The total frame count must equal the sum of all scene frames.

The output is 720 × 1280 for portrait or 1280 × 720 for landscape. An approved short sample is recommended before assembling long videos. Technical verification does not certify visual continuity, factual accuracy, copyright permissions, or suitability for publishing. Those need human review.

## Tests

```bash
python -m unittest -v test_pipeline.py
```

Tests use locally generated, silent solid-color clips, not third-party recordings. They check assembly, validation, missing assets, and overwrite protection.

## Contributing

Bug reports, examples, and pull requests are welcome. Please include a minimal reproducible example and avoid uploading personal footage, credentials, access tokens, or copyrighted media. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. FFmpeg is a separately installed dependency subject to its own licensing and distribution terms.
