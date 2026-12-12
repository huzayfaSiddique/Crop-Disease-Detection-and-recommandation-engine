# HCI Course Project Proposal

## Distinctive Project Title Options
*(Avoid generic `[Agri/Plant/Crop] + [Sense/Care/Guard/AI]` formulas)*

### 1. The Medical & HCI Decision Metaphor (Recommended for HCI)
*Highlighting that the system doesn't just name a disease—it assesses urgency and guides treatment.*
- **CropTriage** *(Selected)* — *CropTriage: An Accessible Decision Support Interface for Crop Health and Intervention*
- **LeafTriage** — *LeafTriage: An Accessible Decision Support Interface for Crop Health*
- **TriageAgro** — *TriageAgro: Human-Centered Plant Pathology & Intervention Advisory*

### 2. Authentic Agricultural Terminology
*Based on real-world farming practices rather than tech jargon.*
- **FieldScout** — *FieldScout: An Explainable Visual Diagnostic Tool for Smallholder Crops*
- **Canopy** — *Canopy: Transparent Crop Pathology & Decision Support System*

### 3. Biological & Botanical Roots (Scientific & Elegant)
*Derived from the actual anatomy of plants and leaf disease biology.*
- **Folio** *(Latin for "leaf" + journal/casebook)* — *Folio: A Human-Centered Diagnostic Interface for Plant Pathology*
- **Stoma** *(Microscopic pores on leaves where pathogens infiltrate)* — *Stoma: Explainable Agro-Diagnostic Decision System*

### 4. Regional & Folk Farming Roots (Culturally Grounded)
*Honoring the actual farmers and land (especially meaningful if designing for regional contexts).*
- **FaslScout** *(From "Fasl" / فصل meaning crop/harvest)* — *FaslScout: Human-Centered Crop Disease Diagnostics*
- **KisanDesk** *(From "Kisan" meaning farmer)* — *KisanDesk: Accessible Agricultural Triage & Pathology Interface*

---

## 1. Executive Summary (Short Version — for Quick Email / Form)

> **CropTriage** is a human-centered web application designed to help farmers, agricultural students, and gardening hobbyists identify crop diseases from leaf photographs and take informed action. While deep learning models can detect plant diseases with high accuracy, existing tools often present opaque technical probabilities and fail to guide users when an image is ambiguous or invalid. This project focuses on the human–AI interaction layer: designing intuitive visual explanations of model confidence, graceful error handling for poor-quality images, and actionable treatment recommendations in clear language. The system features a responsive React/TypeScript frontend connected to a FastAPI backend powered by a MobileNetV3 transfer learning model. The user experience will be formally evaluated through usability testing with 6–10 participants using the System Usability Scale (SUS) and think-aloud protocols.

---

## 2. Comprehensive Project Proposal (Full Academic Version)

### Project Title
**CropTriage: A Human-Centered Decision Support System for Crop Disease Diagnosis using Explainable Deep Learning**

### 1. Problem Statement & Motivation
Crop diseases cause substantial yield losses globally, especially for smallholder farmers and agricultural workers who lack immediate access to plant pathologists. While recent advances in Computer Vision allow machine learning models to detect leaf blights and infections, current agricultural AI tools suffer from critical Human-Computer Interaction (HCI) shortcomings:
- **The "Black Box" Trust Problem:** Showing raw decimal outputs (e.g., `0.942`) confuses non-technical users and fails to communicate what confidence actually means.
- **Fragile Error States:** When users upload blurry images, non-leaf objects, or leaves with ambiguous symptoms, existing systems often output false, confident diagnoses rather than guiding the user to take a better photo.
- **Lack of Actionable Decision Support:** Diagnosing a disease is useless to a farmer unless paired with clear, non-technical prevention and treatment steps.

This project addresses these challenges by developing a Human-Centered AI (HCAI) diagnostic tool where interface usability, explainability, and user trust are prioritized alongside predictive accuracy.

### 2. Project Objectives
1. **Design an Accessible, User-Centered Interface:** Develop an intuitive web interface tailored for users with varying levels of digital literacy, featuring clear visual hierarchy, minimal cognitive load, and high-contrast accessibility.
2. **Design for Explainability & Trust Calibration:** Implement transparent visual indicators for model confidence and clear distinctions between healthy, diseased, and uncertain classifications.
3. **Robust Handling of Edge Cases:** Design helpful error states and feedback loops when images are invalid, out-of-distribution, or ambiguous.
4. **Actionable Knowledge Delivery:** Provide structured, plain-language agronomic remedies (organic controls, chemical interventions, and cultural practices).
5. **Rigorous Usability Evaluation:** Conduct formal usability evaluations with target users to assess task efficiency, cognitive friction, and overall usability satisfaction.

### 3. Key HCI Design Challenges & Focus Areas
- **Confidence Visualization:** Replacing raw percentages with calibrated status indicators (e.g., *High Confidence*, *Moderate Confidence*, *Uncertain — Retake Recommended*).
- **Interactive Image Inspection:** Enabling users to inspect the uploaded image side-by-side with reference symptoms to verify the diagnosis visually.
- **Progressive Disclosure:** Presenting immediate high-level diagnosis first, with expandable tabs for detailed biological symptoms, prevention tips, and chemical/organic treatments to prevent information overload.

### 4. Technical Architecture
- **Frontend (HCI Layer):** React.js, TypeScript, and Tailwind CSS. Emphasizes fast client-side image previewing, responsive mobile-friendly layouts, and accessible UI components.
- **Backend (API Layer):** FastAPI (Python) providing lightweight, asynchronous REST endpoints for image validation, inference, and treatment knowledge retrieval.
- **Machine Learning Engine:** PyTorch utilizing **MobileNetV3** via **Transfer Learning** (pretrained on ImageNet, fine-tuned on the PlantVillage dataset). MobileNetV3 is selected specifically for low inference latency and future edge/mobile feasibility.

### 5. Usability Testing & Evaluation Plan
To measure the HCI success of the application, we will conduct usability evaluations with **6–10 participants**:
- **Protocol:** Scenario-based task walkthroughs combined with Concurrent Think-Aloud (CTA).
- **Evaluated Tasks:**
  1. Uploading a leaf image and interpreting the diagnosis.
  2. Understanding confidence ratings and uncertainty alerts.
  3. Locating actionable organic/chemical treatments.
  4. Recovering from an invalid image upload error.
- **Metrics:**
  - **Quantitative:** Task completion rates, time on task, and **System Usability Scale (SUS)** score (target: $>75$, indicating "Good" to "Excellent" usability).
  - **Qualitative:** User feedback on visual clarity, trust in recommendations, and identified usability pain points.

### 6. Expected Deliverables
1. Complete Figma wireframes and design system.
2. Fully functioning web application (Frontend + Backend + Inference API).
3. Usability testing report with SUS metrics, participant insights, and iterative design improvements.
4. Final project documentation and demonstration.
