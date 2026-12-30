import type { ReactNode } from "react";
import { MapPin } from "lucide-react";
import { Link } from "react-router-dom";

const aboutLinks = [
  { label: "About Us", href: "/#about" },
  { label: "Our Story", href: "/#story" },
  { label: "Our Promise", href: "/#promise" },
  { label: "Why Choose Meatify?", href: "/#why" },
];

const supportLinks = [
  { label: "Contact Us", to: "/information/contact" },
  { label: "Frequently Asked Questions", to: "/information/faq" },
  { label: "Help Centre", to: "/information/help" },
  { label: "Order Tracking", to: "/account" },
];

const policyLinks = [
  { label: "Privacy Policy", to: "/information/privacy" },
  { label: "Terms and Conditions", to: "/information/terms" },
  { label: "Cancellation Policy", to: "/information/cancellation" },
  { label: "Refund Policy", to: "/information/refunds" },
  { label: "Shipping and Delivery Policy", to: "/information/shipping" },
];

const socialLinks = [
  { label: "Instagram", to: "/information/instagram" },
  { label: "Facebook", to: "/information/facebook" },
  { label: "WhatsApp", to: "/information/whatsapp" },
  { label: "Email Support", to: "/information/email" },
];

function FooterColumn({
  title,
  label,
  children,
}: {
  title: string;
  label: string;
  children: ReactNode;
}) {
  return (
    <nav className="footer-column" aria-label={label}>
      <h2>{title}</h2>
      <ul>{children}</ul>
    </nav>
  );
}

export default function SiteFooter() {
  return (
    <footer className="site-footer" id="footer">
      <div className="site-footer-inner">
        <div className="footer-grid">
          <section className="footer-about" aria-labelledby="footer-about-title">
            <h2 id="footer-about-title" className="footer-column-title">About Meatify</h2>
            <Link className="brand footer-brand" to="/#about" aria-label="MEATIFY home">
              <img className="brand-logo" src="/meatify-logo.svg" alt="" />
              <span className="brand-word">MEATIFY<span className="brand-period">.</span><small>FRESHNESS, DELIVERED</small></span>
            </Link>
            <p className="footer-description">
              Thoughtfully sourced chicken, mutton, fish, seafood and eggs—fresh cuts delivered across Bangalore.
            </p>
            <p className="footer-delivery">
              <MapPin size={16} aria-hidden="true" />
              <span>Delivery in configured Bangalore areas. Check your PIN code for availability.</span>
            </p>
            <nav aria-label="About Meatify links">
              <ul className="footer-link-list">
                {aboutLinks.map((item) => (
                  <li key={item.label}><a href={item.href}>{item.label}</a></li>
                ))}
              </ul>
            </nav>
          </section>

          <FooterColumn title="Customer Support" label="Customer support">
            {supportLinks.map((item) => (
              <li key={item.label}><Link to={item.to}>{item.label}</Link></li>
            ))}
          </FooterColumn>

          <FooterColumn title="Policies" label="Policies">
            {policyLinks.map((item) => (
              <li key={item.label}><Link to={item.to}>{item.label}</Link></li>
            ))}
          </FooterColumn>

          <FooterColumn title="Connect with us" label="Connect with us">
            {socialLinks.map((item) => (
              <li key={item.label}><Link to={item.to}>{item.label}</Link></li>
            ))}
            <li className="footer-setup-note">Official social accounts and support contact details have not been provided.</li>
          </FooterColumn>
        </div>

        <div className="footer-bottom">
          <span className="footer-copyright">© {new Date().getFullYear()} MEATIFY. Made for good meals.</span>
          <nav className="footer-portals" aria-label="Staff portals">
            <a href="/admin">Admin portal</a>
            <a href="/delivery">Delivery portal</a>
          </nav>
        </div>
      </div>
    </footer>
  );
}
