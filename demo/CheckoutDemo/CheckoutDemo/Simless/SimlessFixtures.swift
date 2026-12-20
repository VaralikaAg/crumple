#if SIMLESS
import SwiftUI

@MainActor
func simlessFixtures(_ r: SimlessRegistry) {
    r.add("Checkout") { CheckoutView() }
    r.add("Checkout.german") {
        CheckoutView(name: "Maximiliane Freifrau von Hohenstein-Schwarzenberg",
                     cta: "Jetzt kostenpflichtig bestellen")
    }
    r.add("Trip") { TripView() }
    r.add("Trip.german") {
        TripView(destination: "Hohenstein-Schwarzenberg", dates: "12. – 18. Mai",
                 travelers: "2 Reisende", total: "1.248,00 €",
                 cta: "Jetzt kostenpflichtig buchen")
    }
    r.add("Profile") { ProfileView() }
    r.add("Profile.german") { ProfileView(city: "Freiburg im Breisgau", save: "Änderungen jetzt speichern") }
    r.add("TicketDetail") { TicketDetailView() }
    r.add("TicketDetail.german") { TicketDetailView(qr: "QR-Code jetzt anzeigen") }
    r.add("CartSummary") { CartSummaryView() }
    r.add("CartSummary.german") { CartSummaryView(apply: "Rabattcode jetzt anwenden") }
    r.add("Welcome") { WelcomeView() }
    r.add("Welcome.german") { WelcomeView(greeting: "Herzlich willkommen zurück") }
    r.add("TagRow") { TagRowView() }
    r.add("TagRow.german") { TagRowView(tags: ["Reiseerlebnisse", "Feinschmecker", "Musikfestivals"]) }
    r.add("FlightCard") { FlightCardView() }
    r.add("FlightCard.german") { FlightCardView(airport: "Frankfurt am Main") }
    r.add("OrderBar") { OrderBarView() }
    r.add("OrderBar.german") { OrderBarView(total: "1.234,56 €", pay: "Jetzt bezahlen und fortfahren") }
    r.add("StatsHeader") { StatsHeaderView() }
    r.add("StatsHeader.german") { StatsHeaderView(values: ["1.204", "4,8", "12"], labels: ["Schritte", "Bewertung", "Abzeichen"]) }
    r.add("DetailFooter") { DetailFooterView() }
    r.add("DetailFooter.german") { DetailFooterView(favorite: "Zu Favoriten hinzufügen", buy: "Jetzt kaufen") }
    r.add("RatingRow") { RatingRowView() }
    r.add("RatingRow.german") { RatingRowView(share: "Jetzt teilen", count: "12.345 Mal geteilt") }
    r.add("LegacyButton") { LegacyButtonView() }
    r.add("MenuList") { MenuListView() }
    r.add("OrderHistory") { OrderHistoryView() }
    r.add("SearchScreen") { SearchScreenView() }
    r.add("AccountScreen") { AccountScreenView() }
    r.add("ReceiptScreen") { ReceiptScreenView() }
    // viewguard:nexus-states begin
    r.add("Checkout.n0") { CheckoutView(name: "Ana", cta: "Jetzt bezahlen und Karte speichern") }
    r.add("Checkout.n1") { CheckoutView(name: "Ana", cta: "Kreditkartenzahlung") }
    r.add("Checkout.n2") { CheckoutView(name: "María de los Ángeles Fernández-Villalobos Montenegro", cta: "Pay now") }
    r.add("Checkout.n3") { CheckoutView(name: "", cta: "Pay now") }
    r.add("Checkout.n4") { CheckoutView(name: "Ana", cta: "") }
    r.add("Checkout.n5") { CheckoutView(name: "Maximilian Alexander von Hohenberg-Schwarzenbach", cta: "Jetzt bezahlen und Karte für später speichern") }
    r.add("Checkout.n6") { CheckoutView(name: "Ana", cta: "ادفع الآن باستخدام البطاقة المحفوظة") }
    r.add("Checkout.n7") { CheckoutView(name: "Ana", cta: "Pay 1,234,567.89 EUR now") }
    // viewguard:nexus-states end
}
#endif
