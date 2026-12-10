#!/bin/bash
cd "$(dirname "$0")/../.."
K=promo/video/keyframes
STY="Gentle hand-drawn watercolor 2D animation, keep the exact illustration style and character design of the first frame, smooth cinematic camera, cozy product-commercial feel, no text appears."
v(){ python3 promo/scripts/fal_video.py --name "$1" --image "$K/$2.png" --duration "$3" --prompt "$4 $STY" ; }
v s1-opening kf1-opening 5 "Slow cinematic push-in down the golden-hour street. The green tram glides gently past in the background, sunlight flickers, leaves sway, a few birds fly across the sky. The cat mascot waves its paw at the viewer and bobs happily with a little hop." &
v s3-walk kf2-walk 5 "Tracking shot following the cat mascot as it walks forward along the sidewalk with a bouncy step, glancing back and beckoning the viewer to follow. The red map pin ahead pulses and bounces softly, the dashed route draws itself forward on the ground, the tram rolls by in the background." &
v s5-memory kf3-memory 5 "The cat mascot takes a big happy bite of the pineapple bun, crumbs and golden sparkles float in the air, it closes its eyes in delight. The sepia vintage-photo background slowly blooms into warm watercolor color as if a memory comes alive. Very slow camera push-in." &
v s9-ending kf4-ending 6 "Warm afternoon light in the cozy cha chaan teng, steam rises from the milk tea, sticky notes on the cork board flutter gently, dust motes glow in the sunbeams. The cat mascot waves at the viewer with a big smile and tilts its head. Slow gentle dolly in." &
wait; ls -la promo/video/clips
