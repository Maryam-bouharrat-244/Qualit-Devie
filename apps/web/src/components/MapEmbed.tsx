import type { ReactNode } from "react";

const TILE = 256;
const DEFAULT_ZOOM = 16;

function tileCoordinates(latitude: number, longitude: number, zoom: number) {
  const n = 2 ** zoom;
  const latRad = (latitude * Math.PI) / 180;
  return {
    x: ((longitude + 180) / 360) * n,
    y: ((1 - Math.log(Math.tan(latRad) + 1 / Math.cos(latRad)) / Math.PI) / 2) * n,
  };
}

/** Pixel offset of a point from the map centre, for absolutely positioned overlays. */
export function mapOffset(
  center: { latitude: number; longitude: number },
  point: { latitude: number; longitude: number },
  zoom = DEFAULT_ZOOM,
): { x: number; y: number } {
  const a = tileCoordinates(center.latitude, center.longitude, zoom);
  const b = tileCoordinates(point.latitude, point.longitude, zoom);
  return { x: (b.x - a.x) * TILE, y: (b.y - a.y) * TILE };
}

export function MapEmbed({
  latitude,
  longitude,
  title,
  zoom = DEFAULT_ZOOM,
  overlay,
}: {
  latitude: number;
  longitude: number;
  title: string;
  zoom?: number;
  overlay?: ReactNode;
}) {
  const { x: xTile, y: yTile } = tileCoordinates(latitude, longitude, zoom);
  const baseX = Math.floor(xTile);
  const baseY = Math.floor(yTile);
  const offsetX = (xTile - baseX) * TILE;
  const offsetY = (yTile - baseY) * TILE;

  const tiles = [];
  for (let dy = -2; dy <= 2; dy += 1) {
    for (let dx = -3; dx <= 3; dx += 1) {
      tiles.push({
        key: `${dx}:${dy}`,
        src: `https://tile.openstreetmap.org/${zoom}/${baseX + dx}/${baseY + dy}.png`,
        left: `calc(50% + ${Math.round(dx * TILE - offsetX)}px)`,
        top: `calc(50% + ${Math.round(dy * TILE - offsetY)}px)`,
      });
    }
  }

  return (
    <figure className="map-embed">
      <figcaption className="sr-only">{title}</figcaption>
      {tiles.map((tile) => (
        // eslint-disable-next-line @next/next/no-img-element
        <img key={tile.key} className="map-tile" src={tile.src} alt="" style={{ left: tile.left, top: tile.top }} />
      ))}
      <span className="map-halo" aria-hidden="true" />
      {overlay}
      <span className="map-pin" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="40" height="40">
          <path d="M12 22s-7-6.4-7-12a7 7 0 1 1 14 0c0 5.6-7 12-7 12z" fill="#1f6b49" stroke="#fff" strokeWidth="1.6" />
          <circle cx="12" cy="10" r="2.6" fill="#fff" />
        </svg>
      </span>
      <a
        className="map-credit"
        href="https://www.openstreetmap.org/copyright"
        target="_blank"
        rel="noopener noreferrer"
      >
        © OpenStreetMap
      </a>
    </figure>
  );
}
