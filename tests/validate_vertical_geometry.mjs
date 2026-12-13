import assert from "node:assert/strict";

import {
    traceRay
} from "../observatory/spatial/js/trace.js";

import {
    verticalGeometry,
    materialHeight
} from "../observatory/spatial/js/geometry.js";

const geometry = verticalGeometry("atrium");

const grid = [
    [1,1,1,1,1,1,1,1],
    [1,0,4,0,3,0,0,1],
    [1,0,0,0,0,0,0,1],
    [1,1,1,1,1,1,1,1]
];

const player = {
    x:1.5,
    y:1.5,
    angle:0
};

const hits = traceRay(
    grid,player,0,geometry
);

assert.deepEqual(
    hits.map(hit=>hit.material),
    [4,3,1],
    "Ray must continue beyond low furniture"
);

assert.equal(
    hits[0].distance,0.5
);

assert.equal(
    hits[0].exit,1.5
);

assert.ok(
    hits[0].height < geometry.eyeHeight,
    "Table must be below eye level"
);

assert.ok(
    hits[1].height > geometry.eyeHeight,
    "Bookshelf must obstruct eye-level visibility"
);

assert.equal(
    hits.at(-1).height,
    geometry.ceilingHeight
);

for (let i=1; i<hits.length; i++) {
    assert.ok(
        hits[i].distance >= hits[i-1].exit
    );
}

const west = traceRay(
    grid,player,Math.PI,geometry
);

assert.equal(west.length,1);
assert.equal(west[0].material,1);

const kinds = [
    "atrium",
    "concourse",
    "chronological",
    "programme",
    "disciplinary",
    "conceptual",
    "reading",
    "gallery"
];

for (const kind of kinds) {
    const g = verticalGeometry(kind);

    assert.ok(
        g.ceilingHeight >
        materialHeight(3,g)
    );

    assert.ok(
        materialHeight(4,g) <
        g.eyeHeight
    );

    assert.equal(
        materialHeight(1,g),
        g.ceilingHeight
    );

    assert.equal(
        materialHeight(5,g),
        g.ceilingHeight
    );
}

// Test rays in every direction.
for (let i=0; i<720; i++) {
    const angle = i*Math.PI/360;

    const result = traceRay(
        grid,player,angle,geometry
    );

    assert.ok(result.length > 0);

    assert.ok(
        result.every(hit=>
            Number.isFinite(hit.distance) &&
            Number.isFinite(hit.exit) &&
            hit.exit >= hit.distance
        )
    );

    assert.equal(
        result.at(-1).height,
        geometry.ceilingHeight
    );
}

console.log(JSON.stringify({
    architectural_styles:kinds.length,
    angular_samples:720,
    multilayer_traversal:true,
    furniture_visibility:true,
    boundary_termination:true,
    passed:true
},null,2));
