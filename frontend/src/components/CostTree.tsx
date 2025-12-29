import React, { useEffect, useState } from "react";
import { Accordion, AccordionDetails, AccordionSummary, Box, Typography } from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";

export default function CostTree(props: {
  projectKey: string;
  getBreakdown: (jobNo: string) => Promise<any>;
  period1Label: string;
  period2Label: string;
}) {
  const { projectKey, getBreakdown, period1Label, period2Label } = props;
  const [traj, setTraj] = useState<any[]>([]);
  const [meta, setMeta] = useState<any>({});

  useEffect(() => {
    (async () => {
      if (!projectKey) return;
      const b = await getBreakdown(projectKey);
      setTraj(b.trajectory || []);
      setMeta(b.meta || {});
    })();
  }, [projectKey]);

  if (!traj.length) return <Typography>No trajectory data for this project.</Typography>;

  return (
    <Box>
      <Typography mb={2}><b>{projectKey} — {meta.description || ""} ({meta.client || ""})</b></Typography>

      {traj.map((main, i) => (
        <Accordion key={i}>
          <AccordionSummary expandIcon={<ExpandMoreIcon />}>
            <Typography>
              ▶ {main.category ?? "Uncategorized"} | Δ {(Number(main.difference ?? 0) / 1000).toFixed(2)}
            </Typography>
          </AccordionSummary>
          <AccordionDetails>
            <Typography>{period1Label}: {(Number(main.file1_metric ?? 0) / 1000).toFixed(2)}</Typography>
            <Typography>{period2Label}: {(Number(main.file2_metric ?? 0) / 1000).toFixed(2)}</Typography>
            <Typography>Difference: {(Number(main.difference ?? 0) / 1000).toFixed(2)}</Typography>

            {(main.subcategories || []).map((sub: any, j: number) => (
              <Accordion key={j} sx={{ mt: 1 }}>
                <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                  <Typography>
                    ↳ {sub.category ?? "Uncategorized"} | Δ {(Number(sub.difference ?? 0) / 1000).toFixed(2)}
                  </Typography>
                </AccordionSummary>
                <AccordionDetails>
                  <Typography>{period1Label}: {(Number(sub.file1_metric ?? 0) / 1000).toFixed(2)}</Typography>
                  <Typography>{period2Label}: {(Number(sub.file2_metric ?? 0) / 1000).toFixed(2)}</Typography>
                  <Typography>Difference: {(Number(sub.difference ?? 0) / 1000).toFixed(2)}</Typography>

                  {/* children list */}
                  {(sub.children || []).map((kid: any, k: number) => (
                    <Box key={k} sx={{ pl: 2, mt: 1 }}>
                      <Typography>
                        • {kid.category} | {period1Label}: {(Number(kid.file1_metric ?? 0) / 1000).toFixed(2)} |{" "}
                        {period2Label}: {(Number(kid.file2_metric ?? 0) / 1000).toFixed(2)} | Δ{" "}
                        {(Number(kid.difference ?? 0) / 1000).toFixed(2)}
                      </Typography>
                    </Box>
                  ))}
                </AccordionDetails>
              </Accordion>
            ))}
          </AccordionDetails>
        </Accordion>
      ))}
    </Box>
  );
}
