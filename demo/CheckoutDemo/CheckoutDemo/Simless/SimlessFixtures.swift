#if SIMLESS
import SwiftUI

@MainActor
func simlessFixtures(_ r: SimlessRegistry) {
    r.add("Checkout") { CheckoutView() }
    r.add("Checkout.german") {
        CheckoutView(name: "Maximiliane Freifrau von Hohenstein-Schwarzenberg",
                     cta: "Jetzt kostenpflichtig bestellen")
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
    // crumple:nexus-states begin
    r.add("Checkout.n0") { CheckoutView(name: "Ana", cta: "Jetzt sicher bezahlen") }
    r.add("Checkout.n1") { CheckoutView(name: "Ana", cta: "Kostenpflichtige Bestellung jetzt abschließen") }
    r.add("Checkout.n2") { CheckoutView(name: "Maximiliane Alexandrovna von Hohenberg-Zweibrücken", cta: "Pay now") }
    r.add("Checkout.n3") { CheckoutView(name: "Wolfeschlegelsteinhausenbergerdorff", cta: "Pay now") }
    r.add("Checkout.n4") { CheckoutView(name: "", cta: "Pay now") }
    r.add("Checkout.n5") { CheckoutView(name: "Ana", cta: "") }
    r.add("Checkout.n6") { CheckoutView(name: "Maximiliane Alexandrovna von Hohenberg-Zweibrücken", cta: "Kostenpflichtige Bestellung jetzt abschließen") }
    r.add("Checkout.n7") { CheckoutView(name: "محمد بن عبدالرحمن آل سعود", cta: "Pay now") }
    // crumple:nexus-states end
}
#endif
