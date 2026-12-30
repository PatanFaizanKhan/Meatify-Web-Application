import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it } from "vitest";
import FooterInfoPage from "./FooterInfoPage";
import SiteFooter from "./SiteFooter";

afterEach(cleanup);

function renderFooter(path = "/") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/" element={<SiteFooter />} />
        <Route path="/information/:slug" element={<FooterInfoPage />} />
        <Route path="/account" element={<main><h1>Order history</h1></main>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("site footer", () => {
  it("shows all four footer groups and preserves staff portal links", () => {
    renderFooter();

    expect(screen.getByRole("heading", { name: "About Meatify" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Customer support" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Policies" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Connect with us" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Admin portal" })).toHaveAttribute("href", "/admin");
    expect(screen.getByRole("link", { name: "Delivery portal" })).toHaveAttribute("href", "/delivery");
    expect(screen.getByText(`© ${new Date().getFullYear()} MEATIFY. Made for good meals.`)).toBeInTheDocument();
  });

  it("routes support, policy, and social links to honest information pages", () => {
    renderFooter();

    fireEvent.click(screen.getByRole("link", { name: "Contact Us" }));
    expect(screen.getByRole("heading", { name: "Contact Us" })).toBeInTheDocument();
    expect(screen.getByText(/Verified customer-support contact details are not configured/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: "Privacy Policy" }));
    expect(screen.getByRole("heading", { name: "Privacy Policy" })).toBeInTheDocument();
    expect(screen.getByText(/official privacy policy text has not been provided/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: "Instagram" }));
    expect(screen.getByRole("heading", { name: "Instagram" })).toBeInTheDocument();
    expect(screen.getByText(/has not supplied a verified Instagram profile URL/)).toBeInTheDocument();
  });

  it("resolves every support, policy, and social footer destination", () => {
    renderFooter();
    const destinations = [
      ["Frequently Asked Questions", "Frequently Asked Questions"],
      ["Help Centre", "Help Centre"],
      ["Terms and Conditions", "Terms and Conditions"],
      ["Cancellation Policy", "Cancellation Policy"],
      ["Refund Policy", "Refund Policy"],
      ["Shipping and Delivery Policy", "Shipping and Delivery Policy"],
      ["Facebook", "Facebook"],
      ["WhatsApp", "WhatsApp"],
      ["Email Support", "Email Support"],
    ];

    for (const [label, heading] of destinations) {
      fireEvent.click(screen.getByRole("link", { name: label }));
      expect(screen.getByRole("heading", { name: heading, level: 1 })).toBeInTheDocument();
    }
  });

  it("routes order tracking to the existing customer account page", () => {
    renderFooter();

    fireEvent.click(screen.getByRole("link", { name: "Order Tracking" }));

    expect(screen.getByRole("heading", { name: "Order history" })).toBeInTheDocument();
  });

  it("provides serviceable-area and order-tracking answers in the FAQ", () => {
    renderFooter("/information/faq");

    expect(screen.getByRole("heading", { name: "Frequently Asked Questions" })).toBeInTheDocument();
    expect(screen.getByText(/checked by PIN code for configured Bangalore service areas/)).toBeInTheDocument();
    expect(screen.getByText(/view order status and its timeline/)).toBeInTheDocument();
  });
});
