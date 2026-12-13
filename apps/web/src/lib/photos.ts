import credits from "../../public/images/credits.json";

export interface PhotoCredit {
  key: string;
  file: string;
  title: string;
  author: string;
  license: string;
  licenseUrl: string;
  source: string;
}

export const PHOTO_CREDITS: PhotoCredit[] = credits;

export function photo(key: string): PhotoCredit {
  const match = PHOTO_CREDITS.find((item) => item.key === key);
  if (!match) throw new Error(`Unknown photo: ${key}`);
  return match;
}

export function creditLine(item: PhotoCredit): string {
  return `Photo : ${item.author} · ${item.license}`;
}
