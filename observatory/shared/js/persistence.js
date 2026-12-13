const PREFIX = "flyxion.observatory.v1.";

export function saveState(namespace, state) {
    try {
        localStorage.setItem(
            PREFIX + namespace,
            JSON.stringify(state)
        );

        return true;
    } catch {
        return false;
    }
}

export function loadState(namespace, fallback = {}) {
    try {
        const raw = localStorage.getItem(PREFIX + namespace);

        return raw === null
            ? fallback
            : JSON.parse(raw);
    } catch {
        return fallback;
    }
}

export function clearState(namespace) {
    try {
        localStorage.removeItem(PREFIX + namespace);
    } catch {
        // Storage may be unavailable.
    }
}

export function manuscriptURL(id, view = "library") {
    const url = new URL(
        `../../${view}/`,
        import.meta.url
    );

    url.searchParams.set("manuscript", id);

    return url;
}

export function requestedManuscript() {
    return new URL(location.href)
        .searchParams.get("manuscript");
}
