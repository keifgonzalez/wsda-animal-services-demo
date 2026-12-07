# WSDA Animal Services Dashboards

Dashboards for the Washington State Department of Agriculture (WSDA) Animal Services Division: web pages that read
the data files you choose and show them on maps, charts and branded pictures. Nothing is installed, and nothing you
load is uploaded: the pages run in your browser tab.

- **CVI Traceability**: animal movements from certificates of veterinary inspection (WA State, National Flow, County
  Focus and Premise Lookup views; charts, exports, branded pictures).
- **Infrastructure**: facility layers with filters, details, optional CVI activity and a branded picture.
- **Emergency Response**: the positives of an animal disease emergency (HPAI, with New World screwworm as a second
  example), their zones, the sites inside them and the CVI movements that touch them; an Overview, exports, a branded
  picture, and a Report view that makes the monthly HPAI update.

## For WSDA staff

1. Open `site/index.html` in Microsoft Edge or Google Chrome (on the shared drive, double-click
   "Open WSDA Dashboards" in the dashboards' folder).
2. Under "Load your data", pick your files, then open a dashboard.
3. Your files stay on your computer. Exports go to your Downloads folder and can hold locations: handle them as
   sensitive.

More: [`site/README.md`](site/README.md) (opening, loading data, the known limits). Each release on this
repository's Releases page carries a ZIP for the shared drive and the two tools below.

## For developers and other agencies

| Path | What it holds |
|---|---|
| [`site/`](site/README.md) | The pages. There is no build step: open `site/index.html`, or host the `site/` folder as it is. |
| [`tools/work-pc/`](tools/work-pc/README.txt) | The HPAI table check: a double-click file and a base-R script that show an HPAI table's shape and counts as the Emergency page reads them. |
| [`tools/arcgis-zones/`](tools/arcgis-zones/README.txt) | An ArcGIS Pro toolbox for GIS staff: rebuilds the public HPAI map's zones, and a cases table with no locations, from the same HPAI table and by the same rules. |
| [`docs/DEVELOPER_GUIDE.md`](docs/DEVELOPER_GUIDE.md) | How the pages are put together, a file map and where to change what. |
| [`docs/ADAPTING.md`](docs/ADAPTING.md) | Adapting the dashboards for another state or agency: what to change, in order. |
| `VERSION.txt` | The version and its date, as each page's footer shows them. |
| [`NOTICE`](NOTICE) | Copyright and license status. |
| [`SECURITY.md`](SECURITY.md) | How to report a security problem. |

The repository holds no real data: the samples the pages offer for download are synthetic (made up). Third-party
materials keep their own terms: [`site/PROVENANCE.md`](site/PROVENANCE.md). The automated tests are kept in WSDA's
development repository.
