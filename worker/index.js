/**
 * Sothea website: Cloudflare Worker.
 *
 * Serves the static site from the "website" folder and adds one small endpoint:
 *
 *   GET /api/google-rating  ->  { "rating": 4.8, "count": 5, "source": "google" }
 *
 * The endpoint asks Google's Places API (New) for the shop's current rating and
 * number of reviews. The API key stays on the server as a Cloudflare secret
 * (GOOGLE_PLACES_API_KEY) and is never sent to the browser.
 *
 * Answers are kept in Cloudflare's cache until the next Sunday, 00:00 Phnom Penh time.
 * The first visit on or after each Sunday asks Google again, so the numbers update
 * once a week and the cost stays inside Google's free monthly allowance.
 */

const RATING_PATH = "/api/google-rating";
const PLACES_ENDPOINT = "https://places.googleapis.com/v1/places/";
const FIELD_MASK = "rating,userRatingCount";
const REFRESH_WEEKDAY = 0; // Sunday (0 = Sunday ... 6 = Saturday)
const SHOP_UTC_OFFSET_HOURS = 7; // Phnom Penh (ICT, no daylight saving)
const MIN_CACHE_SECONDS = 60;
const GOOGLE_TIMEOUT_MS = 5000;

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    if (url.pathname === RATING_PATH) {
      return handleGoogleRating(request, env, ctx);
    }

    return env.ASSETS.fetch(request);
  },
};

async function handleGoogleRating(request, env, ctx) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return json({ error: "method_not_allowed" }, 405, { Allow: "GET, HEAD" });
  }

  const apiKey = env.GOOGLE_PLACES_API_KEY;
  const placeId = env.GOOGLE_PLACE_ID;
  if (!apiKey || !placeId) {
    // Not set up yet. The page keeps showing the numbers from Sanity.
    return json({ error: "not_configured" }, 503);
  }

  // One shared cache entry per Place ID, whatever query string a visitor adds.
  const cacheKey = new Request(new URL(RATING_PATH + "?place=" + encodeURIComponent(placeId), request.url).toString());
  const cache = caches.default;

  const cached = await cache.match(cacheKey);
  if (cached) return cached;

  let data;
  try {
    data = await fetchPlaceRating(placeId, apiKey);
  } catch (error) {
    console.error("Google rating lookup failed:", error && error.message ? error.message : error);
    return json({ error: "upstream_unavailable" }, 502);
  }

  const response = json(data, 200, {
    "Cache-Control": "public, max-age=" + secondsUntilNextRefresh(new Date()),
  });
  ctx.waitUntil(cache.put(cacheKey, response.clone()));
  return response;
}

async function fetchPlaceRating(placeId, apiKey) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), GOOGLE_TIMEOUT_MS);

  try {
    const res = await fetch(PLACES_ENDPOINT + encodeURIComponent(placeId), {
      headers: {
        "X-Goog-Api-Key": apiKey,
        "X-Goog-FieldMask": FIELD_MASK,
      },
      signal: controller.signal,
    });

    if (!res.ok) {
      // Log only the status. Google's error body can echo request details.
      throw new Error("Places API returned HTTP " + res.status);
    }

    const place = await res.json();
    const rating = Number(place.rating);
    const count = Number(place.userRatingCount);

    return {
      rating: Number.isFinite(rating) && rating > 0 ? Math.round(rating * 10) / 10 : null,
      count: Number.isInteger(count) && count >= 0 ? count : null,
      source: "google",
    };
  } finally {
    clearTimeout(timer);
  }
}

/**
 * Seconds from `now` until the next refresh: Sunday 00:00 in Phnom Penh.
 * Exported for tests.
 */
export function secondsUntilNextRefresh(now) {
  const offsetMs = SHOP_UTC_OFFSET_HOURS * 60 * 60 * 1000;
  const local = new Date(now.getTime() + offsetMs); // read with getUTC* = shop's local time

  let daysAhead = (REFRESH_WEEKDAY - local.getUTCDay() + 7) % 7;
  if (daysAhead === 0) daysAhead = 7; // already Sunday: next refresh is next Sunday

  const nextLocalMidnight = Date.UTC(
    local.getUTCFullYear(),
    local.getUTCMonth(),
    local.getUTCDate() + daysAhead
  );
  const seconds = Math.floor((nextLocalMidnight - local.getTime()) / 1000);
  return Math.max(MIN_CACHE_SECONDS, seconds);
}

function json(body, status, extraHeaders) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "X-Content-Type-Options": "nosniff",
      "Cache-Control": "no-store",
      ...(extraHeaders || {}),
    },
  });
}
