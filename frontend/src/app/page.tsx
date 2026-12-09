import { Navbar } from "@/components/landing/Navbar";
import { Hero } from "@/components/landing/Hero";
import { TrustBar } from "@/components/landing/TrustBar";
import { WhyChooseUs } from "@/components/landing/WhyChooseUs";
import { Writers } from "@/components/landing/Writers";
import { HowItWorks } from "@/components/landing/HowItWorks";
import { Footer } from "@/components/landing/Footer";

export default function Home() {
  return (
    <main>
      <Navbar />
      <Hero />
      <TrustBar />
      <WhyChooseUs />
      <Writers />
      <HowItWorks />
      <Footer />
    </main>
  );
}
