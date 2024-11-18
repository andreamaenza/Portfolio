library(readr)
totale<-as.vector(NULL)
for(j in 1:7){
  vuoto<-as.vector(NULL)
  dataminer <- read_csv(paste("C:/Users/Andrea/Desktop/Schedine/Scraping/",j,".csv",sep=""))
  r1<-seq(1,nrow(dataminer),19)
  r2<-seq(10,nrow(dataminer),19)
  tot<-sort(c(r1,r2))
  dataminer<-dataminer[tot,]
  
  for(i in seq(1,nrow(dataminer),2)){
    vet1<-strsplit(dataminer$`Column 1`[i],"\\s+")[[1]]
    vet2<-strsplit(dataminer$`Column 1`[i+1],"\\s+")[[1]]
    vet1<-as.numeric(vet1)
    vet2<-as.numeric(vet2)
    riga<-c(vet1,vet2)
    vuoto<-rbind(vuoto,riga)
  }
  
  vuoto<-as.data.frame(vuoto)
  totale<-rbind(totale,vuoto)
}
vuoto<-totale

library(caret)
nzv <- nearZeroVar(vuoto, saveMetrics = TRUE)
nominzv<-rownames(nzv[which(nzv$zeroVar==T),])
vuoto<-vuoto[ , !(names(vuoto) %in% nominzv)]
vuoto<-vuoto[ , which( !duplicated( t( vuoto ) ) ) ]
#table(duplicated( t( vuoto ) ))
#vuoto<-vuoto[!duplicated(lapply(vuoto, summary))]
nomicolonne<-c("rating_casa","rating_trasf","tiritot_casa","tiritot_trasf","legni_casa","legni_trasf","tiriinp_casa","tiriinp_trasf","tirifuo_casa","tirifuo_trasf","tiriresp_casa","tiriresp_trasf","possesso_casa","possesso_trasf","tocchi_casa","tocchi_trasf","precpas_casa","precpas_trasf","pastot_casa","pastot_trasf","pascompl_casa","pascompl_trasf","paschiave_casa","paschiave_trasf","dribriu_casa","dribriu_trasf","dribtent_casa","dribtent_trasf","succdrib_casa","succdrib_trasf","duaereivin_casa","duaereivin_trasf","duaereiperc_casa","duaereiperc_trasf","duaereiatt_casa","duaereiatt_trasf","duaereidif_casa","duaereidif_trasf","contriu_casa","contriu_trasf","contcomp_casa","contcomp_trasf","succont_casa","succont_trasf","spaz_casa","spaz_trasf","passint_casa","passint_trasf","angoli_casa","angoli_trasf","precangoli_casa","precangoli_trasf","contsub_casa","contsub_trasf","errori_casa","errori_trasf","falli_casa","falli_trasf","fuorigioco_casa","fuorigioc_trasf")
colnames(vuoto)[1:60]<-nomicolonne
#OKKIO: errori (sezione contrasti subiti), contrasti mancati (sezioni contrasti)

#Devo dare un nome alle variabili, contrassegnando quelle dubbie
#merge tra file quote e dati primi tempi
#L'obiettivo è un po' il seguente: vado a valutare quali partite risultano 
#simili dalla clusterizzazione. Vado a riguardarmele e mi chiedo:"Cosa può diversificare
#questi match?"
#Andiamo a rivedere l'analisi delle corrispondenze e quanto fatto in analisi dati
#Optimal grouping
library(readxl)
riprova2 <- read_excel("C:/Users/Andrea/Desktop/Schedine/quote&info.xlsx")
names(riprova2)
riprova2<-riprova2[,-c(1,2,9,10,11:12,17:22,23,24,25:28)]
riprova2$HomeTeam...7<-substr(riprova2$HomeTeam...7,1,3)
riprova2$AwayTeam...8<-substr(riprova2$AwayTeam...8,1,3)
colnames(riprova2)[5]<-"HomeTeam"
colnames(riprova2)[6]<-"AwayTeam"

riprova2$Giorno_set<-as.factor(riprova2$Giorno_set)
riprova2$HomeTeam<-as.factor(riprova2$HomeTeam)
riprova2$AwayTeam<-as.factor(riprova2$AwayTeam)
riprova2$HTR<-as.factor(riprova2$HTR)
riprova2$Mese<-as.factor(riprova2$Mese)
riprova2$FTR<-as.factor(riprova2$FTR)
evvia<-cbind(riprova2[1:nrow(vuoto),],vuoto)
colnames(evvia)[c(37:40)]<-c("BbMxma2.5","BbAvma2.5","BbMxmi2.5","BbAvmi2.5")

names(evvia)
evvia<-evvia[,-c(1,2,3,4)]

# Modelli classificazione -------------------------------------------------

train.index <- sample(c(1:dim(evvia)[1]), dim(evvia)[1]*0.8) 
train.df <- evvia[train.index, ]
test.df <- evvia[-train.index, ]

fitControl <- trainControl(method = "cv", number=10, classProbs = TRUE)
albero <- train(FTR ~ ., data = train.df, 
                method = "rpart",
                trControl = fitControl, tuneLength=50);albero
Vimportance <- varImp(albero, scale=TRUE)
Vimportance
plot(Vimportance)

#set.seed(7)

best_tree.pred2 <- predict(albero, test.df,type = "raw")
confusionMatrix(best_tree.pred2, test.df$FTR)

#set.seed(7)
best_tree.pred3 <- predict(albero, train.df,type = "raw")
confusionMatrix(best_tree.pred3, train.df$FTR)


# Random forest -----------------------------------------------------------

library(caret)
#seed <- 7
#set.seed(seed)
control <- trainControl(method="cv", number=5, search="grid",classProbs = TRUE)
tunegrid <- expand.grid(.mtry=c(1:50))
randomf <- train(FTR~., data=train.df, method="rf", tuneGrid=tunegrid, ntree=20, trControl=control)

plot(randomf) #5*250*10=12500 alberi largest (codiaz)

randomf$results
getTrainPerf(randomf)
randomf$resample

#set.seed(7)
Vimportance <- varImp(randomf)
head(Vimportance)
plot(Vimportance)

#set.seed(7)
pred_test <- predict(randomf, test.df, type="raw")
pred_test2 <- predict(randomf, train.df, type="raw")

confusionMatrix(pred_test, test.df$FTR)
confusionMatrix(pred_test2, train.df$FTR)


# Nearest neighbor --------------------------------------------------------

fit <- glm(FTR~. , data=train.df, family="binomial")
library(MASS)
selectedMod <- step(fit, direction="both", k = log(nrow(train.df)))
trainnn<-selectedMod$model
colnames(trainnn)[1]<-"company_woco_sanction"
colnames(test.df)[3]<-"company_woco_sanction"
testnn<-test.df[ , (names(test.df) %in% names(trainnn))]

#set.seed(7)

ctrl <- trainControl(method = "cv", number=5 , savePredictions=T,search="grid", classProbs = TRUE)
tunegrid <- expand.grid(k=c(1:50)) #n vicini
knn <- train(company_woco_sanction~., data=trainnn, method="knn",  
             tuneGrid=tunegrid, trControl=ctrl,
             preProcess = c("center", "scale", "nzv","zv"))

knn
plot(knn) #5*250*10=12500 alberi largest (codiaz)

library(caret)

knn$results
getTrainPerf(knn)
knn$resample



pred_test <- predict(knn, testnn, type="raw")
pred_test2 <- predict(knn, trainnn, type="raw")

confusionMatrix(knn)
#Accuracy CV: 0.846

confusionMatrix(pred_test, testnn$company_woco_sanction) #Accuracy test:0.8492
confusionMatrix(pred_test2, trainnn$company_woco_sanction, positive="X1")


# neural net --------------------------------------------------------------

ctrl = trainControl(method="cv", number=5, classProbs = TRUE, search="grid", savePredictions = TRUE)
nnetFit_CV <- train(train.df[,-3], train.df$FTR,
                    method = "nnet", 
                    tuneLength = 5,
                    preProcess = c("center","scale","corr", "zv","nzv"), trControl=ctrl,
                    trace = TRUE,
                    maxit = 100)
names(train.df)
plot(nnetFit_CV)
plot(nnetFit_CV$results[2],nnetFit_CV$results[3])
nnetFit_CV$results
getTrainPerf(nnetFit_CV)

Vimportance <- varImp(nnetFit_CV)
head(Vimportance)
plot(Vimportance)

#set.seed(7)
pred_test <- predict(nnetFit_CV, test.df, type="raw")
pred_test2 <- predict(nnetFit_CV, train.df, type="raw")

confusionMatrix(nnetFit_CV)
#Accuracy CV: 0.8625

confusionMatrix(pred_test, test.df$FTR) #Accuracy test:0.8651
confusionMatrix(pred_test2, train.df$FTR) #Accuracy training:0.8881


# naive bayes -------------------------------------------------------------

trainaiv<-train.df
testnaiv<-test.df

#set.seed(7)
library(caret)
# redo with subset of numeric vars
numeric <- sapply(trainaiv, function(x) is.numeric(x))
numeric <-trainaiv[, numeric]

#set.seed(7)
# library(corrgram)
# corrgram(numeric, order=TRUE,
#          upper.panel=panel.cor, main="vote")
correlatedPredictors = findCorrelation(cor(numeric), cutoff = 0.90, names = TRUE)
correlatedPredictors

#library(PerformanceAnalytics)
#chart.Correlation(numeric , histogram=TRUE, pch=22)
trainaiv<-trainaiv[ , !(names(trainaiv) %in% correlatedPredictors)]
testnaiv<-testnaiv[ , !(names(testnaiv) %in% correlatedPredictors)]
#set.seed(7)
names(trainaiv)
#trainaiv <- trainaiv[,-c(5)]
#testnaiv<-testnaiv[,-c(5)]

nzv <- nearZeroVar(trainaiv, saveMetrics = TRUE) #--> aia, home tactic level e away tactic level sono afflitte da nzv...
nzv<-nzv[-3,]
nominzv<-rownames(nzv[which(nzv$nzv==T),])

names(trainaiv)
trainaiv<-trainaiv[ , !(names(trainaiv) %in% nominzv)]
testnaiv<-testnaiv[ , !(names(testnaiv) %in% nominzv)]

library(klaR)
#set.seed(7)
naive_all4 <- NaiveBayes(FTR ~ ., data = trainaiv, usekernel = TRUE)
naive_all4$apriori #la proporzione del dataset di train
plot(naive_all4)
pred_test <- predict(naive_all4, testnaiv, type="class")
pred_test2 <- predict(naive_all4, trainaiv, type="class")

library(caret)
confusionMatrix(pred_test$class, testnaiv$FTR) #Accuracy test 0.7735
confusionMatrix(pred_test2$class, trainaiv$FTR)


# GBM ---------------------------------------------------------------------

ctrl = trainControl(method="repeatedcv", number=5, repeats = 5, verboseIter = FALSE)
gbm <- train(FTR ~ ., data=trainaiv
                   , method="xgbLinear"
                   , tuneLength = 3
                   , trControl=ctrl
                   , verbose=0)
gbm

pred_test <- predict(gbm, testnaiv, type="raw")
pred_test2 <- predict(gbm, trainaiv, type="raw")

confusionMatrix(pred_test, testnaiv$company_woco_sanction) #Accuracy test 0.7735
confusionMatrix(pred_test2, trainaiv$FTR)
