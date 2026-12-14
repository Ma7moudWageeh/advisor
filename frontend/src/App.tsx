import React, { useState } from "react";
import AppShell from "@/components/layout/AppShell";
import StrategyPage from "@/pages/StrategyPage";
import ContentStudio from "@/components/studio/ContentStudio";
import ContentCalendar from "@/components/calendar/ContentCalendar";
import type { ContentPlanResponse, StrategyRecommendResponse } from "@/api/types";

export const App: React.FC = () => {
  const [currentStep, setCurrentStep] = useState<1 | 2 | 3>(1);
  const [activeStrategy, setActiveStrategy] = useState<StrategyRecommendResponse | null>(null);
  const [activePlan, setActivePlan] = useState<ContentPlanResponse | null>(null);
  const [autoGenerateTrigger, setAutoGenerateTrigger] = useState<number>(0);
  const [calendarRefreshTrigger, setCalendarRefreshTrigger] = useState<number>(0);

  const handleGenerateContentPlan = (strategy: StrategyRecommendResponse) => {
    setActiveStrategy(strategy);
    setAutoGenerateTrigger((prev) => prev + 1);
    setCurrentStep(2);
  };

  const handleScheduledToCalendar = () => {
    setCalendarRefreshTrigger((prev) => prev + 1);
    setCurrentStep(3);
  };

  return (
    <AppShell currentStep={currentStep} onStepChange={setCurrentStep}>
      {/* Tab 1: Strategy Optimizer (LightGBM 504-Candidate Grid) */}
      {currentStep === 1 && (
        <StrategyPage
          initialStrategy={activeStrategy}
          onStrategyGenerated={setActiveStrategy}
          onGenerateContentPlan={handleGenerateContentPlan}
        />
      )}

      {/* Tab 2: AI Content Studio (Groq 4-Part Blueprints, Inline Edit, Regenerate & Approve) */}
      {currentStep === 2 && (
        <ContentStudio
          activeStrategy={activeStrategy}
          plan={activePlan}
          onPlanChange={setActivePlan}
          onScheduledToCalendar={handleScheduledToCalendar}
          autoGenerateTrigger={autoGenerateTrigger}
        />
      )}

      {/* Tab 3: Interactive Content Calendar & Multi-Platform Publishing Queue */}
      {currentStep === 3 && (
        <ContentCalendar
          refreshTrigger={calendarRefreshTrigger}
          onGoToStudio={() => setCurrentStep(2)}
        />
      )}
    </AppShell>
  );
};

export default App;
