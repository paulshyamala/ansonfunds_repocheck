# einvoice-check

A small command-line pre-check for European e-invoices. Point it at an XML file and it prints who invoices whom for how much, then lists the EN 16931 / XRechnung business-rule findings with a plain-language fix hint. It exits with code 1 when there are errors, so you can drop it into CI and catch a broken XRechnung before a customer's system rejects it.

Works on XRechnung (UBL and CII), the XML inside ZUGFeRD / Factur-X PDFs, Peppol BIS Billing 3.0, FatturaPA, Facturae and KSeF. It is a thin wrapper around [eu-einvoice-reader](https://github.com/docfaro-com/eu-einvoice-reader). Everything runs locally; nothing is uploaded.

If you just want to look at a file, the browser version is at https://docfaro.com (XRechnung viewer and validator, no install).

## Use

```sh
npx github:docfaro-com/einvoice-check path/to/rechnung.xml
npx github:docfaro-com/einvoice-check rechnung.xml --lang de
npx github:docfaro-com/einvoice-check a.xml b.xml --json > report.json
```

Requires Node.js 22.12 or newer.

```
$ einvoice-check samples/xrechnung-fehlerhaft.xml --lang en
samples/xrechnung-fehlerhaft.xml  [ubl]
  standard: xrechnung
  number: RE-2026-0421
  payable: 410.50
  ERROR   BR-DE-15  ...
  ERROR   BR-CO-16  ...
  5 error(s), 0 warning(s)
```

Each finding links to a page that explains the rule, the business term and how to fix it (for example `https://docfaro.com/rules/br-de-15/`).

Options: `--lang de|en|fr`, `--json`, `--strict` (warnings also fail). Exit codes: 0 clean, 1 errors found, 2 file unreadable.

### In GitHub Actions

```yaml
- uses: actions/setup-node@v4
  with: { node-version: 22 }
- run: npx github:docfaro-com/einvoice-check build/invoices/*.xml
```

## What it is not

It re-implements the common EN 16931 and XRechnung rules in JavaScript. It does not run the XSD or the official Schematron and it does not verify signatures, so it does not replace the [KoSIT validator](https://github.com/itplr-kosit/validator). Use it as a fast first check.

### Errors are not all equal (German guidance, October 2026)

The German finance ministry's letter of 15 October 2026 (Rn. 22-23, [PDF](https://www.bundesfinanzministerium.de/Content/DE/Downloads/BMF_Schreiben/Steuerarten/Umsatzsteuer/Umsatzsteuer-Anwendungserlass/2026-10-15-obligatorische-elektronische-rechnung.pdf?__blob=publicationFile&v=2)) separates format errors (the file is not valid UBL/CII) from business-rule errors (an EN 16931 or XRechnung rule such as BR-CO-16 fails). A file with a business-rule error but no format error is still an e-invoice for VAT purposes if all mandatory VAT details are present and correct. So for invoices you *receive*, treat a finding as "check these fields", not "this invoice is void". For invoices you *send*, keep failing the build: the buyer's system may still reject them. Issuing dates by country, with sources: [docfaro.com/e-invoicing-deadlines/](https://docfaro.com/e-invoicing-deadlines/).

## Develop

```sh
npm install
npm test
```

The two sample files are synthetic (invented company names).

## Support

If this saved you time, a star on the repo helps others find it. Tips are welcome, pick the network that matches your wallet:

- USDT (TRC20): `TNGdTwE6opH6rmUyoG1JUR7FSyEb4k273R`
- USDT (ERC20 / BEP20 / Polygon) and ETH (Ethereum / Arbitrum / Base): `0x59c43144a862b351fa1086ae842d1327c9d91613`
- BTC: `1RS6tWXHregLfEsiPzVUCUBuhgDg5uTSV`
- USDT (Solana): `HZguEXfTtLChNdJTxAYCbcGscaqikz8JYrEpUhEyeVd9`

## License

MIT. See [LICENSE](LICENSE). XRechnung, ZUGFeRD, Factur-X, Peppol, FatturaPA, Facturae and KSeF are names of standards owned by their respective organisations; this project is not affiliated with any of them.
