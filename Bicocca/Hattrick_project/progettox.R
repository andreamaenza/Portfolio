library(readxl)
Calcio <- read_excel("Calcio.xlsx")
View(Calcio)

sapply(Calcio, function(x)(sum(is.na(x))))

calcio <- na.omit(Calcio)
sapply(calcio, function(x)(sum(is.na(x)))) #ciaociaoNA...

names(calcio)
calcio <- calcio[,-c(1,20,21,26,27)] #tolto id, due variabili con 0 variance, away e home goals


str(calcio)
table(calcio$Home_Tactic_Level)

calcio$Home_Tactic<-as.factor(calcio$Home_Tactic)
calcio$Away_Tactic<-as.factor(calcio$Away_Tactic)
calcio$Punti<-as.factor(calcio$Punti)

calcio$Home_Tactic_Level[calcio$Home_Tactic_Level=="(no tactic)"] = 0
calcio$Away_Tactic_Level[calcio$Away_Tactic_Level=="(no tactic)"] = 0


calcio$Home_Tactic_Level <-as.numeric(calcio$Home_Tactic_Level)
calcio$Away_Tactic_Level<-as.numeric(calcio$Away_Tactic_Level)

str(calcio)
table(calcio$Home_Tactic)


names(calcio)


# Inizializzazione --------------------------------------------------------
table(calcio$Punti)
table(calcio$Punti)/nrow(calcio)

set.seed(7)
score.index <- sample(c(1:dim(calcio)[1]), dim(calcio)[1]*0.1)
diviso <- calcio[-score.index, ]
score <- calcio[score.index, ]

# inizio-Singolo Albero (con error rate cross-validato minimizzato) ------------------------------------------------------------------

set.seed(7)
train.index <- sample(c(1:dim(diviso)[1]), dim(diviso)[1]*0.6) 
train.df <- diviso[train.index, ]
test.df <- diviso[-train.index, ]

table(diviso$Punti)
table(diviso$Punti)/nrow(diviso)

table(train.df$Punti)/nrow(train.df)
table(test.df$Punti)/nrow(test.df)

library(rpart)
library(rpart.plot)

#deeper.ct <- rpart(Punti ~ ., data = train.df, method = "class", cp = 0, minsplit = 1)
#rpart.plot(deeper.ct, type = 4, extra = 1) #--->albero enorme (penalizzazione)

set.seed(7)
deeper.ct <- rpart(Punti ~ ., data = train.df, method = "class", 
               cp = 0, minsplit = 1, xval = 5)
#no pruning

printcp(deeper.ct) #teniamo in considerazione questo albero completo
                   #miglior albero: cp=0.00194932, 35 split, 36 nodi finali
deeper.ct$cptable
deeper.ct$variable.importance

set.seed(7)
best_pruned.ct <- prune(deeper.ct, cp = 0.00194932)
rpart.plot(best_pruned.ct, type = 4, extra = 1)

set.seed(7)
best_tree.pred <- predict(best_pruned.ct, test.df,type = "class")
pr <- predict(best_pruned.ct, test.df,type = "class")

library(caret)
confusionMatrix(best_tree.pred, test.df$Punti, positive="1")

set.seed(7)
best_tree.pred <- predict(best_pruned.ct, train.df,type = "class")
pr <- predict(best_pruned.ct, train.df,type = "class")

library(caret)
confusionMatrix(best_tree.pred, train.df$Punti, positive="1")

#Accuracy train=0.8873 Accuracy test= 0.8467, il modello non overfitta
0.8873*0.95 #-> =0.842935, il modello non overfitta (dato che 0.8467>0.842935)
# Albero con accuracy massimazzata ----------------------------------------

set.seed(7)
train.df$Punti=ifelse(train.df$Punti==1,"yes","no")
train.df$Punti <- as.factor(train.df$Punti)
table(train.df$Punti)/nrow(train.df)

set.seed(7)
fitControl <- trainControl(method = "cv", number=5, classProbs = TRUE)
albero <- train(Punti ~ ., data = train.df, 
                method = "rpart", 
                trControl = fitControl, tuneLength=50);albero

rpart.plot(albero, type = 4, extra = 1)

albero$resample #5 fold della cp con accuracy cv migliore
albero$results
getTrainPerf(albero)
plot(albero)

set.seed(7)
Vimportance <- varImp(albero, scale=TRUE)
Vimportance
plot(Vimportance)

set.seed(7)
test.df$Punti=ifelse(test.df$Punti==1,"yes","no")
test.df$Punti <- as.factor(test.df$Punti)
best_tree.pred2 <- predict(albero, test.df,type = "raw")
confusionMatrix(best_tree.pred2, test.df$Punti, positive="yes")


set.seed(7)
best_tree.pred3 <- predict(albero, train.df,type = "raw")
confusionMatrix(best_tree.pred3, train.df$Punti, positive="yes")

#Accuracy train=0.9041 Accuracy test=0.8396 Accuracy cv massimizzata=0.8204
0.9041*0.95# --> =0.858895, il modello overfitta leggermente (dato che 0.8396<0.858895)

# Confronto tra alberi (a occhio...) --------------------------------------

Accuracy train=0.8873 Accuracy test= 0.8467 [Error rate cv minimizzato=0.3881579]
Accuracy train=0.9041 Accuracy test=0.8396 [Accuracy cv massimizzata=0.8204]

# Naive bayes -------------------------------------------------------------
#non usare caret!!!
#missing data aposto perchè li abbiamo risolti nel dataset inziale
set.seed(7)
calcionb <-diviso
calcionb$Punti=ifelse(calcionb$Punti==1, "c1", "c0")
calcionb$Punti

calcionb$Punti<- as.factor(calcionb$Punti)

set.seed(7)
library(caret)
# redo with subset of numeric vars
numeric <- sapply(calcionb, function(x) is.numeric(x))
numeric <-calcionb[, numeric]

set.seed(7)
library(corrgram)
corrgram(numeric, order=TRUE,
         upper.panel=panel.cor, main="vote")
correlatedPredictors = findCorrelation(cor(numeric), cutoff = 0.90, names = TRUE)
correlatedPredictors

#library(PerformanceAnalytics)
#chart.Correlation(numeric , histogram=TRUE, pch=22)

set.seed(7)
names(calcionb)
calcionb <- calcionb[,-c(16,15,9,14,4,8,3,7)]

#zero variance --> nessun problema
library(funModeling)
library(dplyr)

set.seed(7)
nzv <- nearZeroVar(calcionb, saveMetrics = TRUE) #--> aia, home tactic level e away tactic level sono afflitte da nzv...
nzv
calcionb <- calcionb[,-c(13,14)] #risolviamo zero variance...

# status=df_status(calcionb, print_results = F)
# status%>% arrange(type) 
# status%>% arrange(unique) #controllozerovar
# status%>% arrange(-p_na) #controllo na, no problem

names(calcionb)

#fitto finalmente il modello

set.seed(7)
fattore <- sapply(calcionb, function(x) is.factor(x))
fattore <-calcionb[, fattore]


table(fattore$Punti, fattore$Home_Tactic)
table(fattore$Punti, fattore$Away_Tactic)

set.seed(7)
names(calcionb)
split <- createDataPartition(y=calcionb$Punti, p = 0.66, list = FALSE)
train <- calcionb[split,]
test <-  calcionb[-split,]

library(klaR)
set.seed(7)
naive_all4 <- NaiveBayes(Punti ~ ., data = train, usekernel = TRUE)

naive_all4$apriori #la proporzione del dataset di train
naive_all4$tables$Home_midfield
naive_all4$tables$Home_Tactic #la tattica più probabile per entrambe le classi è la Normal
naive_all4$tables #tutte le verosimiglianze delle variabili categoriali
                  #media e deviazione std della distribuzione per le continue
plot(naive_all4)

# confusion matrix on test
set.seed(7)
pred_test <- predict(naive_all4, test, type="class")
pred_test2 <- predict(naive_all4, train, type="class")
pred_test$posterior[1,]

table(pred_test$class, true=test$Punti)

# confusion matrix on test using caret..we have more statistics

library(caret)
set.seed(7)
confusionMatrix(pred_test$class, test$Punti, positive="c1") #Accuracy test 0.7735
confusionMatrix(pred_test2$class, train$Punti, positive="c1") #Accuacy train: 0.7865


# logistico ----------------------------------------------------------

set.seed(7)
calciolo <- diviso
calciolo$Punti <- as.factor(calciolo$Punti)
nzv <- nearZeroVar(calciolo, saveMetrics = TRUE) #--> aia, home tactic level e away tactic level sono afflitte da nzv...
nzv

calciolo <- calciolo[,-c(13,14)]
set.seed(7)
split <- createDataPartition(y=calciolo$Punti, p = 0.66, list = FALSE)
trainlo <- calciolo[split,]
testlo <-  calciolo[-split,]

#fit <- glm(trainlo$Punti~. , data=trainlo, family="binomial")
#library(MASS)
#step <- stepAIC(fit, direction="both")

levels(trainlo$Punti) <- c("X0", "X1")

set.seed(7)
grid = expand.grid(.alpha=1,.lambda=seq(0, 1, by = 0.01))
Control=trainControl(method= "cv",number=5, classProbs=TRUE)
glm_lasso=train(Punti~.,data=trainlo , method = "glmnet", family ="binomial",
                trControl = Control, tuneGrid=grid)
glm_lasso
# tuning lambda maximizing cv-accuracy (as default)
# we wil see that tuning can be done maximizing what we want: sensitivity, specificity, ASE, loglikelihood, ROC.... 
plot(glm_lasso)
getTrainPerf(glm_lasso)

set.seed(7)
levels(testlo$Punti) <- c("X0", "X1")
testlo$Punti<-as.factor(testlo$Punti)
pred_test <- predict(glm_lasso, testlo, type="raw")
pred_test2 <- predict(glm_lasso, trainlo, type="raw")

confusionMatrix(glm_lasso)
#Accuracy CV: 0.8532
library(caret)
confusionMatrix(pred_test, testlo$Punti, positive="X1") #Accuracy test:0.864
confusionMatrix(pred_test2, trainlo$Punti, positive="X1")#Accuracy training:0.8592

#no overfitting mai nella vita


# Random forest -----------------------------------------------------------
set.seed(7)
calciora <- diviso
calciora$Punti <- as.factor(calciora$Punti)


set.seed(7)
split <- createDataPartition(y=calciora$Punti, p = 0.66, list = FALSE)
trainra <- calciora[split,]
testra <-  calciora[-split,]
levels(trainra$Punti) <- c("X0", "X1")

set.seed(7)
library(caret)
seed <- 7
set.seed(seed)
control <- trainControl(method="cv", number=5, search="grid", classProbs = TRUE)
tunegrid <- expand.grid(.mtry=c(1:20))
randomf <- train(Punti~., data=trainra, method="rf", tuneGrid=tunegrid, ntree=200, trControl=control)


plot(randomf) #5*250*10=12500 alberi largest (codiaz)

randomf$results
getTrainPerf(randomf)
randomf$resample

set.seed(7)
Vimportance <- varImp(randomf)
head(Vimportance)
plot(Vimportance)

set.seed(7)
levels(testra$Punti) <- c("X0", "X1")
testra$Punti<-as.factor(testra$Punti)
pred_test <- predict(randomf, testra, type="raw")
pred_test2 <- predict(randomf, trainra, type="raw")

confusionMatrix(randomf)
#Accuracy CV: 0.864

confusionMatrix(pred_test, testra$Punti, positive="X1") #Accuracy test:0.8619
confusionMatrix(pred_test2, trainra$Punti, positive="X1") #Accuracy training:0.9913
0.9913*0.90

#OVERFITTING AHAHAHAHAH (NOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO)

# met1<-NULL
# met2<-NULL
# punti <-c(50,110,130,170,190)
# contat<-1
# for (i in punti){
#   library(caret)
#   seed <- 7
#   set.seed(seed)
#   control <- trainControl(method="cv", number=5, search="grid", classProbs = TRUE)
#   tunegrid <- expand.grid(.mtry=c(1:10))
#   randomf <- train(Punti~., data=trainra, method="rf", tuneGrid=tunegrid, ntree=i, trControl=control)
#   pred_test <- predict(randomf, testra, type="raw")
#   pred_test2 <- predict(randomf, trainra, type="raw")
#   a<-confusionMatrix(pred_test, testra$Punti, positive="X1")
#   b<-confusionMatrix(pred_test2, trainra$Punti, positive="X1")
#   met1[[contat]] <- a$overall[1]
#   met2[[contat]] <-b$overall[1]
#   contat<-contat+1
# }
# 
# met1
# met2

# Nearest neighbor --------------------------------------------------------

set.seed(7)
calcionn <- diviso
calcionn$Punti <- as.factor(calcionn$Punti)

set.seed(7)
fit <- glm(calcionn$Punti~. , data=calcionn, family="binomial")
library(MASS)
selectedMod <- step(fit, direction="both", k = log(nrow(calcionn)))

names(calcionn)

set.seed(7)
nzv <- nearZeroVar(calcionn, saveMetrics = TRUE) #--> aia, home tactic level e away tactic level sono afflitte da nzv...
nzv
names(calcionn)

calcionn<-calcionn[,c(1,2,5,6,7,8,9,10,11,16,21,22,23)]

set.seed(7)
split <- createDataPartition(y=calcionn$Punti, p = 0.66, list = FALSE)
trainnn <- calcionn[split,]
testnn <-  calcionn[-split,]
levels(trainnn$Punti) <- c("X0", "X1")



set.seed(7)
ctrl <- trainControl(method = "cv", number=5 , savePredictions=T,search="grid", classProbs = TRUE)
tunegrid <- expand.grid(k=c(1:20)) #n vicini
knn <- train(Punti~., data=trainnn, method="knn",  
             tuneGrid=tunegrid, trControl=ctrl,
             preProcess = c("center", "scale"))

knn
plot(knn) #5*250*10=12500 alberi largest (codiaz)

library(caret)

knn$results
getTrainPerf(knn)
knn$resample

levels(testnn$Punti) <- c("X0", "X1")
testnn$Punti<-as.factor(testnn$Punti)
pred_test <- predict(knn, testnn, type="raw")
pred_test2 <- predict(knn, trainnn, type="raw")

confusionMatrix(knn)
#Accuracy CV: 0.846

confusionMatrix(pred_test, testnn$Punti, positive="X1") #Accuracy test:0.8492
confusionMatrix(pred_test2, trainnn$Punti, positive="X1") #Accuracy training:0.8696
#numero di vicini migliore: 16

# Reti neurali ------------------------------------------------------------

calciorn <- calcionn
calciorn$Punti <- as.factor(calciorn$Punti)

set.seed(7)
split <- createDataPartition(y=calciorn$Punti, p = 0.66, list = FALSE)
trainrn <- calciorn[split,]
names(trainnn)
testrn <-  calciorn[-split,]
levels(trainrn$Punti) <- c("X0", "X1")

set.seed(7)
ctrl = trainControl(method="cv", number=5, classProbs = TRUE, search="grid", savePredictions = TRUE)
nnetFit_CV <- train(trainrn[-13], trainrn$Punti,
                    method = "nnet", 
                    tuneLength = 5,
                    preProcess = c("center","scale","corr"), trControl=ctrl,
                    trace = TRUE,
                    maxit = 100)

plot(nnetFit_CV)
plot(nnetFit_CV$results[2],nnetFit_CV$results[3])
nnetFit_CV$results
getTrainPerf(nnetFit_CV)

set.seed(7)
levels(testrn$Punti) <- c("X0", "X1")
testrn$Punti<-as.factor(testrn$Punti)
pred_test <- predict(nnetFit_CV, testrn, type="raw")
pred_test2 <- predict(nnetFit_CV, trainrn, type="raw")

confusionMatrix(nnetFit_CV)
#Accuracy CV: 0.8625

confusionMatrix(pred_test, testrn$Punti, positive="X1") #Accuracy test:0.8651
confusionMatrix(pred_test2, trainrn$Punti, positive="X1") #Accuracy training:0.8881

# Metodi di Ensamble ----------------------------------------------------------------
set.seed(7)
##calcolo posteriors



posterioralbero<-predict(albero, test.df,type = "prob")[c(1:1890),2]
posterioralbero<-as.matrix(posterioralbero)
posteriornb<- predict(naive_all4, test, type="class")$posterior[,2]
posteriornb<-as.matrix(posteriornb)
posteriorrf <- predict(randomf, testra, type="prob")[,2]
posteriorrf<-as.matrix(posteriorrf)
posteriorknn<- predict(knn, testnn, type="prob")[,2]
posteriorknn<-as.matrix(posteriorknn)
posteriorrn <- predict(nnetFit_CV, testrn, type="prob")[,2]
posteriorrn<-as.matrix(posteriorrn)
posteriorlo <- predict(glm_lasso, testlo, type="prob")[,2]
posteriorlo<-as.matrix(posteriorlo)

##dataset ensemble
posterior<-cbind(posterioralbero,posteriorrf,posteriorknn,posteriorrn,posteriorlo,posteriornb)
posterior<-as.data.frame(posterior)
correlatedPredictors = findCorrelation(cor(posterior), cutoff = 0.95, names = TRUE)
correlatedPredictors
str(ensemble)
ensemble<-posterior
ensemble$risultato<-(posterior[,1]+posterior[,2]+posterior[,3]+posterior[,4]+posterior[,5]+posterior[,6])/6
ensemble2<- ensemble[,-3]
ensemble2$somma <- ensemble2[,1]+ensemble2[,2]+ensemble2[,3]+ensemble2[,4]+ensemble2[,5]
ensemble2$V1<-ifelse(ensemble2$V1>0.5,1,-1)
ensemble2$V5<-ifelse(ensemble2$V5>0.5,1,-1)
ensemble2$V6<-ifelse(ensemble2$V6>0.5,1,-1)
ensemble2$V2<-ifelse(ensemble2$V2>0.5,1,-1)
ensemble2$V4<-ifelse(ensemble2$V4>0.5,1,-1)

ensemble2$prediction<-ifelse(ensemble2$somma>0,"X1","X0")
ensemble2$prediction<-as.factor(ensemble2$prediction)

ensemble$prediction<-ifelse(ensemble$risultato>0.5,"X1","X0")
ensemble$prediction<-as.factor(ensemble$prediction)

##confusion matrix
confusionMatrix(ensemble$prediction, testrn$Punti, positive="X1")

confusionMatrix(ensemble2$prediction, testrn$Punti, positive="X1")##accurancy 0.7899


# Stacking ----------------------------------------------------------------

correlatedPredictors = findCorrelation(cor(posterior), cutoff = 0.90, names = TRUE)
correlatedPredictors

posterior <- posterior[,-c(2,3,4)]

posterior$prediction<-ifelse(ensemble$prediction=="X1",1,0)

set.seed(7)
glm_stacking<-glm(prediction~.,data=posterior,family=binomial(link="logit"))

predict(glm_stacking)
plot(sort(glm_stacking$fitted.values))
posteriorglm_stacking<-glm_stacking$fitted.values
caso <- cbind(posterior,posteriorglm_stacking)
stacking<-ifelse(posteriorglm_stacking>0.5,"X1","X0")
stacking<-as.factor(stacking)
confusionMatrix(stacking, testrn$Punti, positive="X1")##accurancy0.8487

# Curve ROC ---------------------------------------------------------------

set.seed(7)

pred_probrO=predict(albero,newdata=test.df,type=c("prob"))[,2]
pred_probr1=predict(naive_all4,newdata=test,type=c("prob"))
pred_probr1<-(pred_probr1$posterior)[,2]
pred_probr2=predict(glm_lasso,newdata=testlo,type=c("prob"))[,2]
pred_probr3=predict(randomf,newdata=testra,type=c("prob"))[,2]
pred_probr4=predict(knn,newdata=testnn,type=c("prob"))[,2]
pred_probr5=predict(nnetFit_CV,newdata=testrn,type=c("prob"))[,2]
pred_probr6=ensemble$risultato
pred_probr7=glm_stacking$fitted.values
library(pROC)
a=roc(Punti ~ pred_probrO, data = test.df)
b=roc(Punti ~ pred_probr1, data = test)
c=roc(Punti ~ pred_probr2, data = testlo)
d=roc(Punti ~ pred_probr3, data = testra)
e=roc(Punti ~ pred_probr4, data = testnn)
f=roc(Punti ~ pred_probr5, data = testrn)
g=roc(Punti ~ pred_probr6, data = testrn)
h=roc(Punti ~ pred_probr7, data = testrn)

metauc <- data.frame(rbind(a$auc,b$auc,c$auc,e$auc,f$auc,g$auc,h$auc))
colnames(metauc)<-"AUC"
nomimod <- c("Albero", "Naive Bayes","Logistico","Nearest neighbor","Rete neurale","Ensemble","Stacking")
metauc<-cbind(nomimod,metauc);

y0=test.df$Punti;y0=ifelse(y0=="yes",1,0)
y1=test$Punti;y1=ifelse(y1=="c1",1,0)
y2=testlo$Punti;y2=ifelse(y2=="X1",1,0)
y3=testra$Punti;y3=ifelse(y3=="X1",1,0)
y4=testnn$Punti;y4=ifelse(y4=="X1",1,0)
y5=testrn$Punti;y5=ifelse(y5=="X1",1,0)
y6=testrn$Punti;y6=ifelse(y6=="X1",1,0)
y7=testrn$Punti;y7=ifelse(y7=="X1",1,0)

# since y=1 is r0  (sensitivity),  y=0 is r1 (specificity)
# our interest is in high specificity (classified r1 on true r1) 

library(ROCR)
pred0 <- prediction(pred_probrO,y0)
pred1 <- prediction(pred_probr1,y1)
pred2 <- prediction(pred_probr2,y2)
pred3 <- prediction(pred_probr3,y3)
pred4 <- prediction(pred_probr4,y4)
pred5 <- prediction(pred_probr5,y5)
pred6 <- prediction(pred_probr6,y6)
pred7 <- prediction(pred_probr7,y7)
# this step do nothing, useful only to have an ROCR object..giving us all metric when varying threshold

# roc curve
roc.perf0 = performance(pred0, measure = "tpr", x.measure = "fpr")
roc.perf1 = performance(pred1, measure = "tpr", x.measure = "fpr")
roc.perf2 = performance(pred2, measure = "tpr", x.measure = "fpr")
roc.perf3 = performance(pred3, measure = "tpr", x.measure = "fpr")
roc.perf4 = performance(pred4, measure = "tpr", x.measure = "fpr")
roc.perf5 = performance(pred5, measure = "tpr", x.measure = "fpr")
roc.perf6 = performance(pred6, measure = "tpr", x.measure = "fpr")
roc.perf7 = performance(pred7, measure = "tpr", x.measure = "fpr")


plot(roc.perf0,col="Green", lwd=2)
par(new=TRUE)
plot(roc.perf1,col="Yellow", lwd=2)
par(new=TRUE)
plot(roc.perf2,col="Brown", lwd=2)
#par(new=TRUE)
#plot(roc.perf3,col="Blue", lwd=2)
par(new=TRUE)
plot(roc.perf4,col="Gray", lwd=2)
par(new=TRUE)
plot(roc.perf5,col="Red", lwd=2)
par(new=TRUE)
plot(roc.perf6,col="Orange", lwd=2)
par(new=TRUE)
plot(roc.perf7,col="Yellowgreen", lwd=2)


legend(
  "bottomright",
  legend = c("Albero", "Naive Bayes", "Logistico", "Nearest Neighbor", "Rete neurale","Ensemble","Stacking"), # traduco le modalità
  fill = c("Green","Yellow","Brown","Gray","Red","Orange","Yellowgreen"),                      # palette
  bg = "white",                               # sfondo bianco
  title = "Modelli",
  cex = 0.8# inserisco il titolo
)

abline(a=0, b= 1,lwd=3)


# Curve lift --------------------------------------------------------------

copy=testlo

copy$predP=predict(glm_lasso,newdata=copy,type="prob")
head(copy$predP)

# use r1=bad as event
copy$predP=predict(glm_lasso,newdata=copy,type="prob")[,1]

library(funModeling)

gain_lift(data = copy, score = 'predP', target = 'Punti')

copy2=testrn

copy2$predP=predict(nnetFit_CV,newdata=copy2,type="prob")
head(copy2$predP)

# use r1=bad as event
copy2$predP=predict(nnetFit_CV,newdata=copy2,type="prob")[,1]

library(funModeling)

gain_lift(data = copy2, score = 'predP', target = 'Punti')

?aggregate


# Scelta della soglia -----------------------------------------------------

acc.perf = performance(pred5, measure = "acc")
plot(acc.perf)

# create a dataset with measures when varying threshold
cut=as.data.frame(acc.perf@x.values)
colnames(cut)="cut"
head(cut)

acc=as.data.frame(acc.perf@y.values)
colnames(acc)="acc"

options(scipen=999)
sceltaso <- cbind(cut,acc);sceltaso

pos_max <- which.max(sceltaso$acc)
pos_max

migliorso<-sceltaso[pos_max,1] #miglior soglia 0.52, garantisce un'accuracy di 0.866


# Prediction data_score ---------------------------------------------------

score <- score[,-23]

posteriorscore <- predict(nnetFit_CV, score, type="prob")[,2]
score$target_p <- ifelse(posteriorscore>migliorso,"1X","2")





