import assert from "node:assert/strict";

import {
    overscanDimensions,
    focalLength,
    expandedFOV
} from "../observatory/spatial/js/overscan.js";

const viewports=[
    [960,540],
    [960,600],
    [960,720],
    [960,960],
    [540,960],
    [960,270],
    [1280,720],
    [1920,1080],
    [961,541]
];

const limits=[
    0,
    Math.PI/12,
    Math.PI/6,
    Math.PI/4,
    Math.PI/2
];

let coverageTests=0;
let opticalTests=0;

for(const [W,H] of viewports) {
    for(const limit of limits) {
        const buffer=overscanDimensions(
            W,H,limit
        );

        for(let i=0;i<=1000;i++) {
            const angle=
                -limit+2*limit*i/1000;

            const c=Math.abs(
                Math.cos(angle)
            );

            const s=Math.abs(
                Math.sin(angle)
            );

            const requiredWidth=W*c+H*s;
            const requiredHeight=H*c+W*s;

            assert.ok(
                buffer.width>=requiredWidth
            );

            assert.ok(
                buffer.height>=requiredHeight
            );

            coverageTests++;
        }

        const originalFocal=focalLength(
            W,Math.PI/3
        );

        const renderFOV=expandedFOV(
            buffer.width,originalFocal
        );

        const renderFocal=focalLength(
            buffer.width,renderFOV
        );

        assert.ok(
            Math.abs(
                originalFocal-renderFocal
            )<1e-9
        );

        opticalTests++;

        assert.equal(
            buffer.width%2,W%2
        );

        assert.equal(
            buffer.height%2,H%2
        );
    }
}

const example=overscanDimensions(
    960,540,Math.PI/6
);

console.log(JSON.stringify({
    coverage_tests:coverageTests,
    optical_invariance_tests:opticalTests,
    viewport_configurations:viewports.length,
    roll_limits:limits.length,
    example,
    rendering_area_multiplier:
        example.width*example.height/
        (960*540),
    passed:true
},null,2));
