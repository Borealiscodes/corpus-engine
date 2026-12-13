export const EYE_HEIGHT = 0.625;

const ceilings = {
    atrium: 5.00,
    concourse: 3.60,
    chronological: 2.85,
    programme: 3.20,
    disciplinary: 3.00,
    conceptual: 2.80,
    reading: 2.20,
    gallery: 2.65
};

export function verticalGeometry(kind) {
    return {
        ceilingHeight: ceilings[kind] || 2.65,
        eyeHeight: EYE_HEIGHT,
        ceilingMaterial:
            kind === "atrium"
                ? "marble"
                : "limestone"
    };
}

export function materialHeight(material, geometry) {
    switch (material) {
        case 1:
            return geometry.ceilingHeight;

        case 2:
            return geometry.ceilingHeight;

        case 3:
            return 1.45;

        case 4:
            return 0.48;

        case 5:
            return geometry.ceilingHeight;

        default:
            return geometry.ceilingHeight;
    }
}

export function objectHeight(object) {
    switch (object.type) {
        case "door":
            return 1.65;

        case "shelf":
        case "book":
            return 1.45;

        default:
            return 1.25;
    }
}
