function hash(text) {
    let h=2166136261;

    for(const char of text) {
        h^=char.charCodeAt(0);
        h=Math.imul(h,16777619);
    }

    return h>>>0;
}

const palettes={
    atrium:[
        ["marble","#a4ae99"],
        ["limestone","#8b9c86"]
    ],
    concourse:[
        ["limestone","#a09878"],
        ["slate","#788a83"]
    ],
    chronological:[
        ["parquet","#b59b79"],
        ["terracotta","#ad8066"],
        ["limestone","#a5a18a"]
    ],
    programme:[
        ["slate","#8095a8"],
        ["marble","#8d9eae"],
        ["parquet","#a39a82"]
    ],
    disciplinary:[
        ["parquet","#a68c72"],
        ["limestone","#929b83"],
        ["terracotta","#ac806a"]
    ],
    conceptual:[
        ["slate","#9290a8"],
        ["marble","#a29db4"],
        ["parquet","#a28b98"]
    ],
    reading:[
        ["parquet","#c1a17b"],
        ["terracotta","#b58a68"]
    ],
    gallery:[
        ["limestone","#849784"],
        ["parquet","#a58c70"],
        ["slate","#84979c"]
    ]
};

export function architecturalIdentity(room,kind) {
    const seed=hash(room.id);
    const options=palettes[kind] || palettes.gallery;

    const [floor,tint]=options[seed%options.length];

    return {
        seed,
        floor,
        tint,
        ornament:(seed>>>8)%5,
        shelving:(seed>>>16)%4,
        illumination:0.8+((seed>>>24)%20)/100
    };
}
