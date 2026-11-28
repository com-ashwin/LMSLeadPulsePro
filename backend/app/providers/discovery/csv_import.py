"""CSV / Bring-Your-Own-List discovery provider."""

from __future__ import annotations

from app.providers.discovery.base import (
    BaseDiscoveryProvider,
    DiscoveredBusiness,
    DiscoveredContactHint,
    DiscoveredPersonHint,
    DiscoveryBatchResult,
    DiscoveryProviderError,
    DiscoveryQuery,
    extract_domain,
)


class CSVImportProvider(BaseDiscoveryProvider):
    provider_id = "csv_import"
    display_name = "CSV / Bring Your Own List"
    requires_api_key = False

    async def discover(self, query: DiscoveryQuery) -> DiscoveryBatchResult:
        if not query.csv_rows:
            raise DiscoveryProviderError("No CSV rows provided for import.")

        businesses: list[DiscoveredBusiness] = []
        warnings: list[str] = []
        for idx, row in enumerate(query.csv_rows[: query.target_count], start=1):
            norm = {str(k).strip().lower(): str(v).strip() for k, v in row.items() if v is not None}
            name = (
                norm.get("company_name")
                or norm.get("company")
                or norm.get("name")
                or norm.get("business_name")
                or ""
            )
            if not name:
                warnings.append(f"Row {idx} skipped: missing company_name.")
                continue

            website = norm.get("website") or norm.get("website_url") or norm.get("url") or None
            if website and "://" not in website:
                website = f"https://{website}"

            email = norm.get("email") or norm.get("work_email") or ""
            phone = norm.get("phone") or norm.get("phone_number") or ""
            dm_name = norm.get("decision_maker") or norm.get("contact_name") or ""
            dm_title = norm.get("title") or norm.get("role") or ""
            linkedin = norm.get("linkedin_url") or norm.get("linkedin") or None

            contacts: list[DiscoveredContactHint] = []
            if email:
                contacts.append(DiscoveredContactHint(contact_type="email", value=email.lower(), source_url=website))
            if phone:
                contacts.append(
                    DiscoveredContactHint(contact_type="phone", value=phone, label="main_line", source_url=website)
                )

            dms: list[DiscoveredPersonHint] = []
            if dm_name:
                dms.append(
                    DiscoveredPersonHint(
                        full_name=dm_name,
                        role_title=dm_title,
                        profile_url=linkedin,
                        source_url=website,
                    )
                )

            businesses.append(
                DiscoveredBusiness(
                    company_name=name,
                    website_url=website,
                    domain=extract_domain(website),
                    industry=norm.get("industry") or query.industry,
                    category=norm.get("category") or query.business_category,
                    location_full=norm.get("location") or norm.get("address") or query.location,
                    city=norm.get("city") or "",
                    state=norm.get("state") or "",
                    country=norm.get("country") or "",
                    description=norm.get("description") or "",
                    company_size=norm.get("company_size") or norm.get("employees") or None,
                    source_provider=self.provider_id,
                    source_url=website or "csv_upload",
                    contacts=contacts,
                    decision_makers=dms,
                )
            )
        return DiscoveryBatchResult(businesses=businesses, warnings=warnings)
