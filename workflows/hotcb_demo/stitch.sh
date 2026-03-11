#!/bin/bash
# Phase 4: Stitch all segments into final video
# Run from the tech_demo_video_maker root directory

OUTPUT_DIR="./output/hotcb_demo"
FINAL="$OUTPUT_DIR/hotcb_demo_final.mp4"

# Build concat list
cat > "$OUTPUT_DIR/concat_list.txt" <<EOF
file '01_hook.mp4'
file '02_setup.mp4'
file '03_live_control.mp4'
file '04_autopilot.mp4'
file '05_recipe_replay.mp4'
file '06_manifold.mp4'
file '07_closer.mp4'
EOF

# Concatenate all segments
ffmpeg -f concat -safe 0 -i "$OUTPUT_DIR/concat_list.txt" \
  -c copy "$FINAL" -y

echo "Final video: $FINAL"
