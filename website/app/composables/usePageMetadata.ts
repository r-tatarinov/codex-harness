import { withTrailingSlash, withoutTrailingSlash } from "ufo";

export function usePageMetadata(
  title: string,
  description: string,
  home = false,
): void {
  const { locale } = useI18n();

  const { domain, googleVerification, bingVerification } =
    useRuntimeConfig().public;
  const slug = withoutTrailingSlash(useRoute().path).replace(/^\/(ru\/?)?/, "");
  const en = withTrailingSlash(domain + slug);
  const ru = withTrailingSlash(domain + "ru/" + slug);
  const russian = locale.value === "ru";
  const url = russian ? ru : en;
  const root = russian ? domain + "ru/" : domain;
  useSeoMeta({
    title,
    description,
    ogTitle: title,
    ogDescription: description,
    ogUrl: url,
    ogType: home ? "website" : "article",
    ogLocale: russian ? "ru_RU" : "en_US",
    ogImageAlt: title,
  });
  defineOgImage("Docs", {
    title,
    description,
    headline: home ? "Roman Tatarinov" : "Codex Harness",
  });
  const graph = pageSchema({ title, description, home, russian, url, root });
  const meta = [
    { name: "twitter:title", content: title },
    { name: "twitter:description", content: description },
    { name: "twitter:image:alt", content: title },
  ];
  if (googleVerification)
    meta.push({
      name: "google-site-verification",
      content: googleVerification,
    });
  if (bingVerification)
    meta.push({ name: "msvalidate.01", content: bingVerification });
  useHead({
    meta,
    link: [
      { rel: "canonical", href: url },
      { rel: "alternate", hreflang: "en", href: en },
      { rel: "alternate", hreflang: "ru", href: ru },
      { rel: "alternate", hreflang: "x-default", href: en },
    ],
    script: [
      {
        type: "application/ld+json",
        innerHTML: JSON.stringify({
          "@context": "https://schema.org",
          "@graph": graph,
        }).replaceAll("<", "\\u003c"),
      },
    ],
  });
}

function pageSchema({
  title,
  description,
  home,
  russian,
  url,
  root,
}: {
  title: string;
  description: string;
  home: boolean;
  russian: boolean;
  url: string;
  root: string;
}): object[] {
  const { repository, pypi, contact } = useAppConfig();
  const { domain, version } = useRuntimeConfig().public;
  const name = "Codex Harness";
  const author = {
    "@type": "Person",
    name: "Roman Tatarinov",
    email: contact,
  };
  const website = {
    "@type": "WebSite",
    "@id": domain + "#website",
    url: domain,
    name,
    author,
    inLanguage: ["en", "ru"],
  };
  const software = {
    name,
    author,
    url: root,
    description,
    license: repository + "/blob/master/LICENSE",
    sameAs: [repository, pypi],
  };
  return home
    ? [
        website,
        {
          ...software,
          "@type": "SoftwareSourceCode",
          codeRepository: repository,
          programmingLanguage: ["Python", "JavaScript", "TypeScript", "Vue"],
        },
        {
          ...software,
          "@type": "SoftwareApplication",
          softwareVersion: version,
          applicationCategory: "DeveloperApplication",
          downloadUrl: pypi,
        },
      ]
    : [
        {
          "@type": "TechArticle",
          headline: title,
          description,
          author,
          url,
          inLanguage: russian ? "ru" : "en",
          isPartOf: { "@id": website["@id"] },
        },
        {
          "@type": "BreadcrumbList",
          itemListElement: [
            { "@type": "ListItem", position: 1, name, item: root },
            { "@type": "ListItem", position: 2, name: title, item: url },
          ],
        },
      ];
}
