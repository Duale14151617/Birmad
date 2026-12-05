// Emblem and institution name shown by the app (printed documents, ID cards, the verification page, sign-in, header).
export interface Emblem { img: string; name: string; name_so?: string; alt: string }

/** The institution's name in the interface language (falls back to English when no Somali name is set). */
export const emblemName = (e: Emblem, lang: string): string => (lang === "so" && e.name_so) || e.name;

export const brand: { primary: Emblem; motto: string } = {
  primary: { img: "/birmad-badge.png", name: "Birmad Force", name_so: "Ciidanka Birmadka Booliiska", alt: "Birmad Force badge" },
  // Official motto, in Somali as approved. Shown as written in both interface languages.
  motto: "Kordhinta tirada ciidanka, tayeynta aqooneed, taakulaynta qalabeed iyo ku taxnaanta sharciyeed",
};
