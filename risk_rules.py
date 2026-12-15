from typing import List, Optional


class RiskAnalysisRules:
    # Genererar affärsregler, renoveringsrisk, schabloner och riktade frågor
    # till mäklaren baserat på verifierade eller uppskattade faktadata.
    # Påminnelse: current_year/2026 är hårdkodat: se över vid årsskifte eller via regelpaket.

    @staticmethod
    def calculate_renovation_risk(building_year: Optional[int], last_pipe_renovation_year: Optional[int] = None) -> float:
        if not building_year:
            return 0.3

        current_year = 2026
        effective_year = last_pipe_renovation_year if last_pipe_renovation_year else building_year
        age = current_year - effective_year

        if age > 50:
            return 1.0
        elif age > 30:
            return 0.6
        elif age > 15:
            return 0.2
        return 0.0

    @staticmethod
    def estimate_default_debt_per_sqm(building_year: Optional[int]) -> float:
        if not building_year:
            return 6000.0

        current_year = 2026
        age = current_year - building_year

        if age < 5:
            return 13000.0
        elif age < 20:
            return 9000.0
        elif age < 40:
            return 6000.0
        else:
            return 4000.0

    @staticmethod
    def generate_buyer_questions(
        building_year: Optional[int],
        is_tomtratt: bool,
        has_commercial_revenue: bool,
        association_debt_per_sqm: float
    ) -> List[str]:
        questions = []

        if building_year and (2026 - building_year) < 3:
            questions.append("Nyproduktion: Finns det räntegarantier från byggherren? När löper dessa ut?")

        if is_tomtratt:
            questions.append("Tomträtt: När löper nuvarande tomträttsavgäld ut, och vad är kommunens aviserade höjning?")

        if has_commercial_revenue:
            questions.append("Lokalintäkter: Hur stor del av intäkterna kommer från lokaler, och hur långa är hyresavtalen?")

        if association_debt_per_sqm > 10000:
            questions.append(f"Hög belåning ({association_debt_per_sqm:.0f} kr/m²): Vad är snitträntan och räntebindningstiden för föreningens lån?")

        return questions