import { Link, useParams } from "react-router-dom";
import SiteFooter from "./SiteFooter";

type InfoPageContent = {
  title: string;
  paragraphs?: string[];
  questions?: { question: string; answer: string }[];
};

const policyNotice = (policy: string): InfoPageContent => ({
  title: policy,
  paragraphs: [
    `The official ${policy.toLowerCase()} text has not been provided for this website. Meatify needs to supply approved wording before this policy can be published.`,
  ],
});

const infoPages: Record<string, InfoPageContent> = {
  contact: {
    title: "Contact Us",
    paragraphs: [
      "Verified customer-support contact details are not configured on this website. Meatify needs to supply an official support email address or phone number before customers can contact the team here.",
    ],
  },
  faq: {
    title: "Frequently Asked Questions",
    questions: [
      {
        question: "Where does Meatify deliver?",
        answer: "Delivery availability is checked by PIN code for configured Bangalore service areas. Use the location checker on the storefront before ordering.",
      },
      {
        question: "How can I track an order?",
        answer: "Sign in and open Order Tracking to view order status and its timeline.",
      },
      {
        question: "Can I cancel an order?",
        answer: "The account page shows a cancellation action for orders that are currently eligible. Any broader cancellation terms need to be supplied by Meatify.",
      },
      {
        question: "How do I contact customer support?",
        answer: "An official support email address or phone number has not been provided for this website yet.",
      },
    ],
  },
  help: {
    title: "Help Centre",
    paragraphs: [
      "You can check Bangalore delivery availability with the storefront PIN-code checker and review order status and timelines from your account.",
      "A dedicated help-centre contact channel has not been supplied. Meatify needs to provide verified support details.",
    ],
  },
  privacy: policyNotice("Privacy Policy"),
  terms: policyNotice("Terms and Conditions"),
  cancellation: policyNotice("Cancellation Policy"),
  refunds: policyNotice("Refund Policy"),
  shipping: policyNotice("Shipping and Delivery Policy"),
  instagram: {
    title: "Instagram",
    paragraphs: ["Meatify has not supplied a verified Instagram profile URL. Provide the official account link to connect this channel."],
  },
  facebook: {
    title: "Facebook",
    paragraphs: ["Meatify has not supplied a verified Facebook profile URL. Provide the official account link to connect this channel."],
  },
  whatsapp: {
    title: "WhatsApp",
    paragraphs: ["Meatify has not supplied an official WhatsApp number or click-to-chat link. Provide the verified contact to connect this channel."],
  },
  email: {
    title: "Email Support",
    paragraphs: ["Meatify has not supplied a verified customer-support email address. Provide the official address to enable email support."],
  },
};

export default function FooterInfoPage() {
  const { slug = "" } = useParams<{ slug: string }>();
  const page = infoPages[slug] ?? {
    title: "Information unavailable",
    paragraphs: ["This information page could not be found. Return to the MEATIFY storefront."],
  };

  return (
    <>
      <main className="footer-info-page">
        <header className="footer-info-header">
          <Link className="brand" to="/" aria-label="MEATIFY home">
            <img className="brand-logo" src="/meatify-logo.svg" alt="" />
            <span className="brand-word">MEATIFY<span className="brand-period">.</span><small>FRESHNESS, DELIVERED</small></span>
          </Link>
          <Link className="footer-info-shop-link" to="/">Back to the shop</Link>
        </header>
        <article className="footer-info-content">
          <span className="eyebrow">MEATIFY CUSTOMER INFORMATION</span>
          <h1>{page.title}</h1>
          {page.paragraphs?.map((paragraph) => <p key={paragraph}>{paragraph}</p>)}
          {page.questions?.map((item) => (
            <section className="footer-info-question" key={item.question}>
              <h2>{item.question}</h2>
              <p>{item.answer}</p>
            </section>
          ))}
          <Link className="footer-info-return" to="/">Return to the shop</Link>
        </article>
      </main>
      <SiteFooter />
    </>
  );
}
